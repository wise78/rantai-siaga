"""CLI: `rantai-worker [--once]` — MAGMA pollers, escalation and dispatch (one process)."""

import argparse
import asyncio
import logging

from app.clock import Clock, SystemClock
from app.config import Settings, get_settings
from app.db import init_db
from app.db import session as open_session
from app.domain.cards import CardLibrary
from app.domain.delivery import dispatch_outbox
from app.domain.escalation import escalation_tick
from app.domain.geo import DesaIndex
from app.domain.gladi import expire_drills
from app.domain.pipeline import Pipeline
from app.magma.client import MagmaClient
from app.paths import CARDS, DESA_FILES
from app.worker.jobs import default_jobs
from app.worker.runner import WorkerContext, run_forever, run_once


def build_context(settings: Settings | None = None, clock: Clock | None = None) -> WorkerContext:
    settings = settings or get_settings()
    clock = clock or SystemClock()
    engine = init_db(settings.db_path)
    client = MagmaClient(settings, engine, clock)
    index = DesaIndex.load(DESA_FILES) if DESA_FILES else None
    cards = CardLibrary.load(CARDS)
    ctx = WorkerContext(settings=settings, engine=engine, client=client, clock=clock,
                        jobs=default_jobs(settings), index=index)
    if index is not None:
        pipeline = Pipeline(index=index, cards=cards, names={"MER": "MERAPI", "SLA": "SLAMET"},
                            delivery_mode=settings.delivery_mode)
        ctx.on_event.append(pipeline.hook)
    sms_status = "ANTRE" if settings.sms_gateway_token else "SIM"
    ntfy = None
    if settings.ntfy_url and settings.jwt_secret:
        from app.channels.ntfy import NtfyPublisher

        ntfy = NtfyPublisher(base_url=settings.ntfy_url.rstrip("/"),
                             token=settings.ntfy_publish_token.get_secret_value() if settings.ntfy_publish_token else None,
                             public_base_url=settings.public_base_url.rstrip("/"),
                             link_secret=settings.jwt_secret.get_secret_value())

    def tick_dispatch(c: WorkerContext, now) -> None:
        with open_session(c.engine) as s:
            dispatch_outbox(s, now, cards, sms_status, ntfy=ntfy)

    def tick_escalation(c: WorkerContext, now) -> None:
        with open_session(c.engine) as s:
            escalation_tick(s, now)

    def tick_drills(c: WorkerContext, now) -> None:
        with open_session(c.engine) as s:
            expire_drills(s, now)

    ctx.ticks.extend([tick_dispatch, tick_escalation, tick_drills])
    return ctx


def main() -> None:
    parser = argparse.ArgumentParser(description="Rantai Siaga worker")
    parser.add_argument("--once", action="store_true", help="run due jobs once and exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ctx = build_context()
    asyncio.run(run_once(ctx) if args.once else run_forever(ctx))


if __name__ == "__main__":
    main()
