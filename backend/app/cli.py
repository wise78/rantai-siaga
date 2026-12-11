"""CLI: `rantai-init` — create the database and load villages + hazard profiles."""

import logging

from app.config import get_settings
from app.db import init_db, session
from app.paths import DESA_FILES, PROFILES
from app.seed import load_reference_data


def init() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    engine = init_db(settings.db_path)
    with session(engine) as s:
        count = load_reference_data(s, DESA_FILES, PROFILES)
        s.commit()
    print(f"database {settings.db_path}: {count} villages loaded")
