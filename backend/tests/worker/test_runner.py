from datetime import UTC, datetime, timedelta

import pytest
from app.clock import FakeClock
from app.config import Settings
from app.db import init_db
from app.magma.client import MagmaClient, MagmaUnavailable
from app.models import HazardEvent, PollJob
from app.worker.jobs import default_jobs
from app.worker.runner import WorkerContext, run_once
from sqlmodel import Session, select

T0 = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)


@pytest.fixture
def engine(tmp_path):
    return init_db(str(tmp_path / "t.db"))


def ctx_with(engine, jobs, clock=None):
    clock = clock or FakeClock(T0)
    settings = Settings(magma_mode="replay")
    return WorkerContext(settings=settings, engine=engine, client=MagmaClient(settings, engine, clock),
                         clock=clock, jobs=jobs)


async def test_job_failure_keeps_runner_alive(engine):
    ran = []

    async def boom(ctx):
        raise RuntimeError("boom")

    async def ok(ctx):
        ran.append("ok")

    ctx = ctx_with(engine, {"a_boom": (60, boom), "b_ok": (60, ok)})
    await run_once(ctx)

    assert ran == ["ok"]
    with Session(engine) as s:
        a = s.get(PollJob, "a_boom")
        assert "boom" in a.last_error and a.consecutive_failures == 1
        assert a.next_run_at.replace(tzinfo=UTC) == T0 + timedelta(seconds=60)


async def test_retry_at_respected_in_next_run(engine):
    async def limited(ctx):
        raise MagmaUnavailable("rate_limited", retry_at=T0 + timedelta(seconds=600))

    ctx = ctx_with(engine, {"x": (60, limited)})
    await run_once(ctx)
    with Session(engine) as s:
        assert s.get(PollJob, "x").next_run_at.replace(tzinfo=UTC) == T0 + timedelta(seconds=600)


async def test_job_not_run_before_due(engine):
    calls = []

    async def job(ctx):
        calls.append(1)

    clock = FakeClock(T0)
    ctx = ctx_with(engine, {"j": (300, job)}, clock)
    await run_once(ctx)
    clock.advance(100)
    await run_once(ctx)
    clock.advance(201)
    await run_once(ctx)
    assert len(calls) == 2


async def test_replay_once_creates_events_then_zero(engine):
    clock = FakeClock(datetime(2026, 11, 25, 6, 0, tzinfo=UTC))  # fixture ground movement published 05:21 UTC
    ctx = ctx_with(engine, default_jobs(Settings(magma_mode="replay")), clock)

    await run_once(ctx)
    with Session(engine) as s:
        first = len(s.exec(select(HazardEvent)).all())
    clock.advance(2 * 86400)
    await run_once(ctx)
    with Session(engine) as s:
        second = len(s.exec(select(HazardEvent)).all())

    assert first > 0
    assert second == first


async def test_ticks_keep_running_while_a_slow_job_is_busy(engine, monkeypatch):
    # Review #7: dispatch/escalation must not wait for a long poller such as gm_forecast
    import asyncio

    from app.worker import runner

    monkeypatch.setattr(runner, "TICK_SECONDS", 0.01)
    release = asyncio.Event()

    async def slow(ctx):
        await release.wait()

    ticks = []
    ctx = ctx_with(engine, {"slow": (60, slow)})
    ctx.ticks.append(lambda c, now: ticks.append(now))
    task = asyncio.create_task(runner.run_forever(ctx))
    try:
        for _ in range(200):
            if len(ticks) >= 2:
                break
            await asyncio.sleep(0.01)
        assert len(ticks) >= 2, "ticks stalled behind the slow job"
    finally:
        release.set()
        task.cancel()


async def test_first_run_stores_official_recommendation(engine):
    # Walkthrough finding: var_* sorted before volcano_status, so on first boot the VAR had no row to land in
    from app.models import VolcanoStatus

    ctx = ctx_with(engine, default_jobs(Settings(magma_mode="replay")), FakeClock(datetime(2026, 12, 11, 6, 0, tzinfo=UTC)))
    await run_once(ctx)
    with Session(engine) as s:
        mer = s.get(VolcanoStatus, "MER")
    assert mer is not None and mer.rekomendasi and mer.var_published_at is not None
