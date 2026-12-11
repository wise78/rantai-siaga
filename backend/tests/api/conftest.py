import hashlib
from datetime import timedelta

import pytest
from app.api.main import create_app
from app.api.security import hash_password
from app.clock import FakeClock
from app.config import Settings
from app.db import init_db
from app.domain.delivery import create_alerts_and_deliveries, dispatch_outbox
from app.domain.targeting import Target
from app.models import AdminUser, Contact, Desa, DrillRun, HazardEvent, VolcanoStatus
from fastapi.testclient import TestClient
from sqlmodel import Session

from tests.conftest import T0

CSRF = {"X-Requested-With": "rantai"}
RAW_TOKENS = {"KADES": "tok-kades-0123456789abcdef", "RELAWAN": "tok-relawan-0123456789abcdef"}


def sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


@pytest.fixture
def env(tmp_path, cards):
    settings = Settings(magma_mode="replay", jwt_secret="x" * 40, sms_gateway_token="gw-secret-123456",
                        db_path=str(tmp_path / "api.db"))
    engine = init_db(settings.db_path)
    clock = FakeClock(T0)
    with Session(engine, expire_on_commit=False) as s:
        s.add(AdminUser(username="admin", password_hash=hash_password("admin-pass-123"), role="admin"))
        juri = AdminUser(username="juri", password_hash=hash_password("juri-pass-123"), role="demo")
        s.add(juri)
        s.flush()
        s.add(Desa(kode="34.04.17.2004", nama="Kepuharjo", kecamatan="Cangkringan", kabupaten="Kabupaten Sleman",
                   area="merapi", lat=-7.6, lng=110.45))
        contacts = {}
        for i, role in enumerate(["KADES", "RELAWAN", "NAKES", "TAKMIR", "CADANGAN", "CAMAT"]):
            c = Contact(kode_desa="34.04.17.2004", role=role, nama=f"Petugas Simulasi {i:03d}",
                        phone=f"+628000000{i:04d}", access_token_hash=sha(RAW_TOKENS.get(role, f"other-{i}")))
            s.add(c)
            contacts[role] = c
        s.add(VolcanoStatus(code="MER", name="Merapi", level=3, status_text="Level III (Siaga)", since="2020-11-05",
                            fetched_at=T0, event_level=3, rekomendasi="1. Asli\r\n2. Dua"))
        run = DrillRun(scenario_id="merapi_siaga", started_at=T0, clock_factor=30.0, started_by=juri.id)
        s.add(run)
        s.commit()
        event = HazardEvent(kind="VOLCANO_LEVEL", source_ref="MER:3:2020-11-05", volcano_code="MER", level=3,
                            status_text="Level III (Siaga)", title="Gunung Merapi: Level III (Siaga)",
                            rekomendasi_asli="1. Asli", fetched_at=T0, drill_run_id=run.id)
        s.add(event)
        s.commit()
        create_alerts_and_deliveries(s, event, [Target("34.04.17.2004", "KRB3", "x")], cards, T0, "demo")
        dispatch_outbox(s, T0, cards)
    app = create_app(settings=settings, engine=engine, clock=clock, cards=cards, stream_max_seconds=0)
    client = TestClient(app, base_url="http://localhost")
    return {"client": client, "engine": engine, "clock": clock, "contacts": contacts, "drill": run.id,
            "settings": settings}


def login(client, user="admin", password="admin-pass-123"):
    return client.post("/api/auth/login", json={"username": user, "password": password}, headers=CSRF)


def later(env, minutes):
    env["clock"].advance(timedelta(minutes=minutes).total_seconds())
