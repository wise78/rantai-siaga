"""CLI: `rantai-init` — create the database and load villages + hazard profiles."""

import logging

from app.config import get_settings
from app.db import init_db, session
from app.paths import DESA_FILES, PROFILES
from app.seed import load_reference_data, seed_contacts, seed_users


def init() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    engine = init_db(settings.db_path)
    with session(engine) as s:
        count = load_reference_data(s, DESA_FILES, PROFILES)
        s.commit()
    print(f"database {settings.db_path}: {count} villages loaded")


def seed() -> None:
    """`rantai-seed [--reset]`: reference data, admin/juri accounts and synthetic village staff."""
    import argparse

    from sqlmodel import delete

    from app.models import (
        Alert,
        Contact,
        Delivery,
        DeliveryLog,
        DrillRun,
        EventsSeq,
        HazardEvent,
        SmsInbox,
        SmsOutbox,
    )

    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="remove all drills and synthetic contacts first")
    args = parser.parse_args()
    settings = get_settings()
    if settings.jwt_secret is None:
        raise SystemExit("Set JWT_SECRET in .env first (staff links are derived from it).")
    engine = init_db(settings.db_path)
    with session(engine) as s:
        if args.reset:
            for model in (DeliveryLog, SmsOutbox, SmsInbox, EventsSeq):
                s.exec(delete(model))
            s.exec(delete(Delivery))
            s.exec(delete(Alert))
            s.exec(delete(HazardEvent).where(HazardEvent.drill_run_id > 0))
            s.exec(delete(DrillRun))
            s.exec(delete(Contact).where(Contact.is_simulated == True))
        load_reference_data(s, DESA_FILES, PROFILES)
        s.commit()
        generated = seed_users(s, *(p.get_secret_value() if p else None
                                    for p in (settings.admin_password, settings.juri_password)))
        created = seed_contacts(s, settings.jwt_secret.get_secret_value())
        s.commit()
    for username, password in generated:
        print(f"akun {username} dibuat, kata sandi: {password}  (catat sekarang, tidak ditampilkan lagi)")
    print(f"{created} kontak simulasi dibuat")
