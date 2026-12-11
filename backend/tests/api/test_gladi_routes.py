import json

import pytest
from app.api.main import create_app
from app.api.security import hash_password, petugas_token
from app.clock import FakeClock
from app.config import Settings
from app.db import init_db
from app.models import AdminUser, Desa, DesaProfile
from app.seed import seed_contacts
from fastapi.testclient import TestClient
from sqlmodel import Session

from tests.api.conftest import CSRF, login
from tests.conftest import T0

SECRET = "y" * 40


def test_petugas_token_deterministic_and_secret_bound():
    assert petugas_token(SECRET, 5) == petugas_token(SECRET, 5)
    assert petugas_token(SECRET, 5) != petugas_token(SECRET, 6)
    assert petugas_token(SECRET, 5) != petugas_token("z" * 40, 5)


@pytest.fixture
def gl(tmp_path, cards):
    settings = Settings(magma_mode="replay", jwt_secret=SECRET, db_path=str(tmp_path / "g.db"))
    engine = init_db(settings.db_path)
    with Session(engine, expire_on_commit=False) as s:
        s.add(AdminUser(username="juri", password_hash=hash_password("juri-pass-123"), role="demo"))
        s.add(AdminUser(username="juri2", password_hash=hash_password("juri-pass-123"), role="demo"))
        s.add(Desa(kode="33.02.01.2001", nama="Cirahab", kecamatan="Lumbir", kabupaten="Kabupaten Banyumas",
                   area="banyumas", lat=-7.47, lng=109.03))
        s.add(DesaProfile(kode="33.02.01.2001", krb="{}", gm_max="Tinggi",
                          gm_forecast=json.dumps({"month": "2026-12", "zona_perki_max": "Tinggi"})))
        s.commit()
        assert seed_contacts(s, SECRET) == 6
        s.commit()
    from app.domain.geo import DesaIndex

    ring = [[109.02, -7.48], [109.04, -7.48], [109.04, -7.46], [109.02, -7.46], [109.02, -7.48]]
    index = DesaIndex([{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
                        "properties": {"kode": "33.02.01.2001", "nama": "Cirahab", "kecamatan": "Lumbir",
                                       "kabupaten": "Kabupaten Banyumas", "area": "banyumas",
                                       "centroid": [-7.47, 109.03]}}])
    from app.domain.cards import CardLibrary
    from app.paths import CARDS

    app = create_app(settings=settings, engine=engine, clock=FakeClock(T0), cards=CardLibrary.load(CARDS),
                     index=index, stream_max_seconds=0)
    return TestClient(app, base_url="http://localhost")


def test_gladi_start_contacts_and_staff_link(gl):
    login(gl, "juri", "juri-pass-123")
    scenarios = gl.get("/api/gladi/scenarios").json()
    assert {s["id"] for s in scenarios} >= {"prakiraan_banyumas"}
    run = gl.post("/api/gladi/start", json={"scenario_id": "prakiraan_banyumas"}, headers=CSRF).json()
    villages = gl.get(f"/api/gladi/{run['drill_run_id']}/contacts").json()
    assert villages[0]["nama"] == "Cirahab"
    kades = next(c for c in villages[0]["contacts"] if c["role"] == "KADES")
    assert kades["link"].startswith("/d/") and "****" in kades["phone"]
    token = kades["link"][3:]
    me = gl.get("/api/petugas/me", headers={"X-Petugas-Token": token}).json()
    assert me["deliveries"][0]["is_drill"] is True
    assert me["deliveries"][0]["card"]["judul"] == "Prakiraan gerakan tanah bulan ini"


def test_other_demo_user_cannot_stop_drill(gl):
    login(gl, "juri", "juri-pass-123")
    run = gl.post("/api/gladi/start", json={"scenario_id": "prakiraan_banyumas"}, headers=CSRF).json()
    gl.cookies.clear()
    login(gl, "juri2", "juri-pass-123")
    assert gl.post(f"/api/gladi/{run['drill_run_id']}/stop", headers=CSRF).status_code == 403


def test_gladi_start_leaves_real_queue_to_the_worker(gl):
    # Review #2: starting a drill must only send the drill's own deliveries; real ones belong to the worker
    from app.domain.delivery import create_alerts_and_deliveries
    from app.domain.targeting import Target
    from app.models import Delivery, HazardEvent, SmsOutbox
    from sqlmodel import select

    engine = gl.app.state.ctx.engine
    with Session(engine, expire_on_commit=False) as s:
        real = HazardEvent(kind="GM_FORECAST", source_ref="real-1", level=3, status_text="Tinggi",
                           title="Prakiraan", fetched_at=T0, drill_run_id=0)
        s.add(real)
        s.commit()
        create_alerts_and_deliveries(s, real, [Target("33.02.01.2001", "GT_PRAKIRAAN", "x")],
                                     gl.app.state.ctx.cards, T0, "live")
        s.commit()
    login(gl, "juri", "juri-pass-123")
    gl.post("/api/gladi/start", json={"scenario_id": "prakiraan_banyumas"}, headers=CSRF)
    with Session(engine) as s:
        real_states = {d.state for d in s.exec(select(Delivery).where(Delivery.drill_run_id == 0)).all()}
        real_sms = s.exec(select(SmsOutbox).where(SmsOutbox.drill_run_id == 0)).all()
    assert real_states == {"ANTRE"}
    assert real_sms == []


def test_demo_user_cannot_read_another_demo_users_drill(gl):
    # Review #9: one judge's Gladi stays invisible to another judge session
    login(gl, "juri", "juri-pass-123")
    run = gl.post("/api/gladi/start", json={"scenario_id": "prakiraan_banyumas"}, headers=CSRF).json()["drill_run_id"]
    event_id = gl.get(f"/api/bpbd/overview?drill_run_id={run}").json()["events"][0]["id"]
    gl.cookies.clear()
    login(gl, "juri2", "juri-pass-123")
    assert gl.get(f"/api/bpbd/overview?drill_run_id={run}").status_code == 403
    assert gl.get(f"/api/sim/sms?drill_run_id={run}").status_code == 403
    assert gl.post("/api/sim/sms/reply", json={"phone": "+62800", "text": "1", "drill_run_id": run},
                   headers=CSRF).status_code == 403
    assert gl.get(f"/api/bpbd/report/{event_id}").status_code == 403
    assert gl.get(f"/api/stream?drill_run_id={run}").status_code == 403


def test_gladi_start_sends_pushes_after_the_response_not_inside_it(gl):
    # On the VM, ~500 sequential ntfy calls made "Mulai Gladi" hang for minutes. The request only prepares them.
    sent: list[list] = []

    class StubNtfy:
        def prepare(self, contact, card, event, ack_token_raw, is_drill):
            return ("job", contact.id, is_drill)

        def send_all(self, jobs):
            sent.append(list(jobs))
            return len(jobs)

        def publish(self, *args, **kwargs):
            raise AssertionError("pushes must not be published one by one inside the request")

    gl.app.state.ctx.ntfy = StubNtfy()
    login(gl, "juri", "juri-pass-123")
    res = gl.post("/api/gladi/start", json={"scenario_id": "prakiraan_banyumas"}, headers=CSRF)
    assert res.status_code == 200
    assert len(sent) == 1 and len(sent[0]) >= 1
    assert all(job[2] is True for job in sent[0])
