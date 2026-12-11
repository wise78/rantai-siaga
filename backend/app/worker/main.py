"""CLI: `rantai-worker [--once]` — MAGMA pollers, escalation and dispatch (one process)."""

import argparse
import asyncio
import logging

from app.clock import Clock, SystemClock
from app.config import Settings, get_settings
from app.db import init_db
from app.domain.geo import DesaIndex
from app.magma.client import MagmaClient
from app.paths import DESA_FILES
from app.worker.jobs import default_jobs
from app.worker.runner import WorkerContext, run_forever, run_once


def build_context(settings: Settings | None = None, clock: Clock | None = None) -> WorkerContext:
    settings = settings or get_settings()
    clock = clock or SystemClock()
    engine = init_db(settings.db_path)
    client = MagmaClient(settings, engine, clock)
    index = DesaIndex.load(DESA_FILES) if DESA_FILES else None
    return WorkerContext(settings=settings, engine=engine, client=client, clock=clock,
                         jobs=default_jobs(settings), index=index)


def main() -> None:
    parser = argparse.ArgumentParser(description="Rantai Siaga worker")
    parser.add_argument("--once", action="store_true", help="run due jobs once and exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ctx = build_context()
    asyncio.run(run_once(ctx) if args.once else run_forever(ctx))


if __name__ == "__main__":
    main()
