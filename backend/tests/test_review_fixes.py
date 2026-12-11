"""Regression tests for the final review findings (each written before its fix)."""

import logging
from datetime import UTC, datetime, timedelta

import httpx
import respx
from app.channels.sms import handle_inbound_sms
from app.clock import FakeClock
from app.config import Settings
from app.db import init_db
from app.domain.delivery import apply_action, create_alerts_and_deliveries, dispatch_outbox
from app.domain.escalation import escalation_tick
from app.domain.targeting import Target
from app.magma.client import MagmaClient
from app.models import Delivery, MagmaSnapshot, SmsOutbox
from sqlmodel import select

from tests.conftest import T0

BASE = "https://vsi.esdm.go.id/data"
STATUS = "/api/v2/volcano/list/status-date"
TARGET = [Target("34.04.17.2004", "KRB3", "x")]


# --- #1 env token flip-flop -------------------------------------------------------------------
@respx.mock
async def test_expired_env_token_not_readopted_after_fresh_login(tmp_path):
    engine = init_db(str(tmp_path / "t.db"))
    respx.post(f"{BASE}/api/login/stakeholder").mock(return_value=httpx.Response(200, json={"token": "fresh"}))

    def responder(request):
        ok = request.headers["Authorization"] == "Bearer fresh"
        return httpx.Response(200 if ok else 401, json={})

    respx.get(f"{BASE}{STATUS}").mock(side_effect=responder)
    clock = FakeClock(T0)
    settings = Settings(magma_mode="live", magma_token="expired-env", magma_app_id="a", magma_secret_key="b")
    client = MagmaClient(settings, engine, clock)
    outcomes = []
    for _ in range(5):
        try:
            await client.get(STATUS)
            outcomes.append("ok")
        except Exception as exc:  # noqa: BLE001
            outcomes.append(getattr(exc, "reason", "err"))
        clock.advance(70)
    assert outcomes[0] == "unauthorized" and outcomes[1:] == ["ok", "ok", "ok", "ok"]


# --- #12 snapshot retention -------------------------------------------------------------------
@respx.mock
async def test_snapshot_stored_only_when_payload_changes(tmp_path):
    engine = init_db(str(tmp_path / "t.db"))
    respx.get(f"{BASE}/api/public/cap/feed").mock(return_value=httpx.Response(200, text="<feed/>"))
    client = MagmaClient(Settings(magma_mode="live"), engine, FakeClock(T0))
    for _ in range(3):
        await client.get("/api/public/cap/feed", auth=False)
    from sqlmodel import Session

    with Session(engine) as s:
        assert len(s.exec(select(MagmaSnapshot)).all()) == 1


# --- #10 URL-encoded secrets in logs ----------------------------------------------------------
@respx.mock
async def test_url_encoded_secret_never_logged(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    engine = init_db(str(tmp_path / "t.db"))
    respx.post(f"{BASE}/api/login/stakeholder").mock(return_value=httpx.Response(200, json={"token": "tok-123456"}))
    respx.get(f"{BASE}{STATUS}").mock(return_value=httpx.Response(200, json={}))
    client = MagmaClient(Settings(magma_mode="live", magma_app_id="app-1", magma_secret_key="se+cr/et=x?&9"),
                         engine, FakeClock(T0))
    await client.get(STATUS)
    assert "se+cr/et" not in caplog.text and "se%2Bcr%2Fet" not in caplog.text


# --- #3 closed ref is not redirected; #4 demo-held cards cannot be confirmed ---------------------
def _two_alerts(db, cards, event, drill=0, mode="live"):
    event.drill_run_id = drill
    create_alerts_and_deliveries(db, event, TARGET, cards, T0, mode)
    create_alerts_and_deliveries(db, event, TARGET, cards, T0 + timedelta(seconds=1), mode)
    dispatch_outbox(db, T0, cards)


def test_reply_with_closed_ref_does_not_touch_other_delivery(db, cards, village, merapi_event):
    _two_alerts(db, cards, merapi_event)
    kades = [d for d in db.exec(select(Delivery)).all() if d.role == "KADES"]
    first = kades[0]
    phone = village[0].phone
    assert handle_inbound_sms(db, phone, f"3 {first.ref_code}", T0) == "applied"
    assert handle_inbound_sms(db, phone, f"3 {first.ref_code}", T0 + timedelta(seconds=5)) == "ignored"
    db.refresh(kades[1])
    assert kades[1].state == "TERKIRIM"


def test_demo_held_delivery_cannot_be_confirmed(db, cards, village, merapi_event):
    merapi_event.drill_run_id = 0
    create_alerts_and_deliveries(db, merapi_event, TARGET, cards, T0, "demo")
    held = db.exec(select(Delivery)).first()
    assert apply_action(db, held, 1, "pwa", T0) is False
    assert held.state == "SIAP_KIRIM_DEMO"
    assert handle_inbound_sms(db, village[0].phone, "1", T0) == "ignored"


# --- #8 resend through gateway and drill-scoped usage SMS ---------------------------------------
def test_t1_resend_queued_for_gateway_when_original_went_through_gateway(db, cards, village, merapi_event):
    for c in village:
        c.is_simulated = False
        db.add(c)
    db.commit()
    merapi_event.drill_run_id = 0
    create_alerts_and_deliveries(db, merapi_event, TARGET, cards, T0, "live")
    dispatch_outbox(db, T0, cards, sms_status="ANTRE")
    for m in db.exec(select(SmsOutbox)).all():  # gateway picked them up
        m.status = "TERKIRIM"
        db.add(m)
    db.commit()
    escalation_tick(db, T0 + timedelta(minutes=16))
    resent = [m for m in db.exec(select(SmsOutbox)).all() if m.body.startswith("[ULANG]")]
    assert resent and {m.status for m in resent} == {"ANTRE"}


def test_usage_sms_in_drill_visible_in_simulator(db, cards, village, merapi_event):
    merapi_event.drill_run_id = 9
    create_alerts_and_deliveries(db, merapi_event, TARGET, cards, T0, "demo")
    dispatch_outbox(db, T0, cards)
    assert handle_inbound_sms(db, village[0].phone, "halo", T0, drill_run_id=9) == "usage_sent"
    usage = db.exec(select(SmsOutbox).where(SmsOutbox.body.startswith("[RANTAI SIAGA] Format"))).one()
    assert usage.drill_run_id == 9


# --- #6 old items are history, not new events ---------------------------------------------------
def test_old_ground_movement_is_not_a_new_event(db):
    from app.domain.ingest import ingest_ground_movement
    from app.magma.parsers import GroundMovement

    old = GroundMovement("gm-old", T0 - timedelta(days=30), -7.4, 109.2, "KAB", "KEC", "DESA", "Lama", None, None)
    fresh = GroundMovement("gm-new", T0 - timedelta(hours=2), -7.4, 109.2, "KAB", "KEC", "DESA", "Baru", None, None)
    assert ingest_ground_movement(db, old, T0) is None
    assert ingest_ground_movement(db, fresh, T0) is not None


def test_event_staleness_judged_from_published_at(db):
    from app.domain.dashboard import event_view
    from app.models import HazardEvent

    e = HazardEvent(kind="EARTHQUAKE", source_ref="e", published_at=T0 - timedelta(days=3), fetched_at=T0)
    assert event_view(e, T0)["stale"] is True


def _unused():  # keep imports referenced for linters
    return datetime, UTC


# --- #5 rule 8.x gaps -------------------------------------------------------------------------
def _drill_event(**kw):
    from app.models import HazardEvent

    base = {"kind": "VOLCANO_LEVEL", "source_ref": "MER:3", "volcano_code": "MER", "level": 3, "status_text": "Level III (Siaga)",
                "title": "Gunung Merapi: Level III (Siaga)", "rekomendasi_asli": "1. Asli",
                "published_at": T0 - timedelta(days=30), "fetched_at": T0, "drill_run_id": 7}
    base.update(kw)
    return HazardEvent(**base)


def test_toa_script_for_drill_says_latihan_and_replayed():
    from app.domain.toa import toa_script

    text = toa_script(_drill_event(), None, "Kepuharjo", T0)
    assert text.splitlines()[0].startswith("LATIHAN")
    assert "diputar ulang" in text and "diambil" not in text


def test_drill_attribution_labels_replay_time():
    from app.domain.dashboard import event_attribution

    text = event_attribution(_drill_event())
    assert "diputar ulang" in text and "Diambil" not in text
    assert "bukan kanal peringatan resmi PVMBG" in text
    real = event_attribution(_drill_event(drill_run_id=0))
    assert "Diambil" in real and "diputar ulang" not in real


def test_event_view_and_report_carry_attribution_bmkg_included():
    from app.domain.dashboard import event_view

    view = event_view(_drill_event(kind="BMKG_RAIN", drill_run_id=0, title="Hujan lebat"), T0)
    assert view["attribution"].startswith("Sumber: BMKG")
    assert "MAGMA Indonesia, PVMBG" in view["attribution"]


def test_public_status_flags_old_var_recommendation(db):
    from app.domain.dashboard import public_status
    from app.models import VolcanoStatus

    db.add(VolcanoStatus(code="MER", name="Merapi", level=3, status_text="Level III (Siaga)", since="2020-11-05",
                         fetched_at=T0, event_level=3, rekomendasi="1. Lama", var_published_at=T0 - timedelta(hours=8)))
    db.add(VolcanoStatus(code="SLA", name="Slamet", level=2, status_text="Level II (Waspada)", since="2025-01-01",
                         fetched_at=T0, event_level=2, rekomendasi="Baru", var_published_at=T0 - timedelta(hours=2)))
    db.commit()
    settings = Settings(magma_mode="live", magma_token="t")
    out = {v["code"]: v for v in public_status(db, settings, db.get_bind(), T0)["volcanoes"]}
    assert out["MER"]["rekomendasi_stale"] is True
    assert out["SLA"]["rekomendasi_stale"] is False


# --- #7 ntfy after commit ---------------------------------------------------------------------
def test_ntfy_published_only_after_dispatch_commit(db, village, merapi_event, cards):
    from sqlmodel import Session

    create_alerts_and_deliveries(db, merapi_event, TARGET, cards, T0, "live")
    db.commit()
    engine = db.get_bind()
    seen = []

    class Probe:
        def publish(self, contact, delivery, card, event, raw, is_drill):
            with Session(engine) as other:  # a second connection sees committed rows only
                seen.append(other.get(Delivery, delivery.id).state)
            return True

    dispatch_outbox(db, T0, cards, ntfy=Probe())
    assert seen and set(seen) == {"TERKIRIM"}


# --- re-graded minor: report reach in demo mode -----------------------------------------------
def test_report_excludes_demo_held_villages_from_reach(db, village, merapi_event, cards):
    from app.domain.dashboard import event_report

    create_alerts_and_deliveries(db, merapi_event, TARGET, cards, T0, "demo")  # real event, nothing sent
    db.commit()
    metrics = event_report(db, merapi_event.id)["metrics"]
    assert metrics["villages"] == 0
    assert metrics["demo_held"] == 1
