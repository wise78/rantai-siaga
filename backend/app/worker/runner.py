"""Restart-safe worker loop: schedules live in the poll_job table (spec §5, §6.1)."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy.engine import Engine
from sqlmodel import Session

from app.clock import Clock, as_utc
from app.config import Settings
from app.db import session as open_session
from app.domain.geo import DesaIndex
from app.magma.client import MagmaClient, MagmaUnavailable
from app.magma.parsers import VarReport, VolcanoRef
from app.models import HazardEvent, PollJob

log = logging.getLogger(__name__)

JobFn = Callable[["WorkerContext"], Awaitable[None]]
EventHook = Callable[[Session, HazardEvent, "WorkerContext"], None]
TickFn = Callable[["WorkerContext", datetime], None]
TICK_SECONDS = 5


@dataclass
class WorkerContext:
    settings: Settings
    engine: Engine
    client: MagmaClient
    clock: Clock
    jobs: dict[str, tuple[int, JobFn]]
    refs: dict[str, VolcanoRef] = field(default_factory=dict)
    var_cache: dict[str, VarReport] = field(default_factory=dict)
    on_event: list[EventHook] = field(default_factory=list)
    ticks: list[TickFn] = field(default_factory=list)
    index: DesaIndex | None = None
    wms_delay_s: float = 0.34

    def handle_events(self, session: Session, events: list[HazardEvent | None]) -> None:
        for event in events:
            if event is not None:
                for hook in self.on_event:
                    hook(session, event, self)


def _due_jobs(ctx: WorkerContext, now: datetime) -> list[str]:
    due = []
    with open_session(ctx.engine) as s:
        for name in sorted(ctx.jobs):  # deterministic; the volcano jobs are moved to the front below
            row = s.get(PollJob, name)
            if row is None:
                s.add(PollJob(name=name, interval_s=ctx.jobs[name][0], next_run_at=now))
                due.append(name)
            elif row.next_run_at is None or as_utc(row.next_run_at) <= now:
                due.append(name)
        s.commit()
    # names, then status rows, then everything else: VAR reports need a status row to land in
    for name in ("volcano_status", "volcano_list"):
        if name in due:
            due.remove(name)
            due.insert(0, name)
    return due


async def run_jobs(ctx: WorkerContext) -> None:
    now = ctx.clock.now()
    for name in _due_jobs(ctx, now):
        interval, fn = ctx.jobs[name]
        next_run = now + timedelta(seconds=interval)
        error: str | None = None
        try:
            await fn(ctx)
        except MagmaUnavailable as exc:
            error = f"MAGMA: {exc}"
            if exc.retry_at and exc.retry_at > next_run:
                next_run = exc.retry_at
        except Exception as exc:  # a broken job must never stop the others
            log.exception("job %s failed", name)
            error = f"{type(exc).__name__}: {exc}"
        with open_session(ctx.engine) as s:
            row = s.get(PollJob, name) or PollJob(name=name, interval_s=interval)
            row.interval_s, row.next_run_at = interval, next_run
            if error:
                row.last_error, row.consecutive_failures = error, row.consecutive_failures + 1
            else:
                row.last_error, row.consecutive_failures, row.last_ok_at = None, 0, now
            s.add(row)
            s.commit()


def run_ticks(ctx: WorkerContext) -> None:
    now = ctx.clock.now()
    for tick in ctx.ticks:
        try:
            tick(ctx, now)
        except Exception:
            log.exception("tick %s failed", getattr(tick, "__name__", tick))


async def run_once(ctx: WorkerContext) -> None:
    await run_jobs(ctx)
    run_ticks(ctx)


async def _jobs_loop(ctx: WorkerContext) -> None:
    while True:
        await run_jobs(ctx)
        await asyncio.sleep(TICK_SECONDS)


async def _ticks_loop(ctx: WorkerContext) -> None:
    while True:  # own loop and thread: dispatch/escalation never wait for a slow poller (gm_forecast)
        await asyncio.to_thread(run_ticks, ctx)
        await asyncio.sleep(TICK_SECONDS)


async def run_forever(ctx: WorkerContext) -> None:
    await asyncio.gather(_jobs_loop(ctx), _ticks_loop(ctx))
