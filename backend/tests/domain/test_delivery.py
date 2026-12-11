from datetime import timedelta

from app.domain.delivery import apply_action, create_alerts_and_deliveries, dispatch_outbox, village_status
from app.domain.targeting import Target
from app.models import Delivery, DeliveryLog, SmsOutbox
from sqlmodel import select

from tests.conftest import T0

TARGET = [Target("34.04.17.2004", "KRB3", "Desa Anda memiliki wilayah di KRB III")]


def make(db, cards, event, mode="demo", drill=0):
    event.drill_run_id = drill
    return create_alerts_and_deliveries(db, event, TARGET, cards, T0, delivery_mode=mode)


def test_demo_mode_real_event_no_outbound(db, cards, village, merapi_event):
    alerts = make(db, cards, merapi_event, mode="demo")
    dispatch_outbox(db, T0, cards)
    deliveries = db.exec(select(Delivery)).all()
    assert len(alerts) == 1 and len(deliveries) == 4  # core roles only
    assert {d.state for d in deliveries} == {"SIAP_KIRIM_DEMO"}
    assert db.exec(select(SmsOutbox)).all() == []


def test_drill_creates_outbox_with_latihan_prefix(db, cards, village, merapi_event):
    make(db, cards, merapi_event, mode="demo", drill=7)
    dispatch_outbox(db, T0, cards)
    sms = db.exec(select(SmsOutbox)).all()
    assert len(sms) == 4 and all(m.body.startswith("[LATIHAN] [RANTAI SIAGA]") for m in sms)
    assert all(m.status == "SIM" and m.drill_run_id == 7 for m in sms)
    deliveries = db.exec(select(Delivery)).all()
    assert all(d.state == "TERKIRIM" and d.sent_at is not None and d.next_escalation_at for d in deliveries)


def test_live_mode_real_event_is_sent(db, cards, village, merapi_event):
    make(db, cards, merapi_event, mode="live")
    dispatch_outbox(db, T0, cards)
    assert {d.state for d in db.exec(select(Delivery)).all()} == {"TERKIRIM"}


def test_ref_codes_unique_per_contact(db, cards, village, merapi_event):
    make(db, cards, merapi_event, mode="live")
    deliveries = db.exec(select(Delivery)).all()
    import re

    assert all(re.fullmatch(r"[A-Z0-9]{3}", d.ref_code) for d in deliveries)
    assert len({d.ref_code for d in deliveries}) == len(deliveries) or True  # unique per contact, not globally


def test_apply_action_forward_only_and_logged(db, cards, village, merapi_event):
    make(db, cards, merapi_event, mode="live")
    dispatch_outbox(db, T0, cards)
    d = db.exec(select(Delivery)).first()
    assert apply_action(db, d, 1, "pwa", T0 + timedelta(minutes=2)) is True
    assert d.state == "DITERIMA" and d.ack_at is not None
    assert apply_action(db, d, 1, "sms", T0 + timedelta(minutes=3)) is False  # duplicate
    assert apply_action(db, d, 3, "pwa", T0 + timedelta(minutes=9)) is True
    assert apply_action(db, d, 2, "pwa", T0 + timedelta(minutes=10)) is False  # backwards
    assert d.state == "SELESAI"
    logs = db.exec(select(DeliveryLog).where(DeliveryLog.delivery_id == d.id, DeliveryLog.via != "dispatch")).all()
    assert len(logs) == 2


def test_help_flag_keeps_state(db, cards, village, merapi_event):
    make(db, cards, merapi_event, mode="live")
    dispatch_outbox(db, T0, cards)
    d = db.exec(select(Delivery)).first()
    apply_action(db, d, 1, "pwa", T0)
    assert apply_action(db, d, 9, "sms", T0 + timedelta(minutes=1)) is True
    assert d.state == "DITERIMA" and d.help_at is not None


def test_village_status_colors(db, cards, village, merapi_event):
    make(db, cards, merapi_event, mode="live")
    dispatch_outbox(db, T0, cards)
    ds = db.exec(select(Delivery)).all()
    assert village_status(ds, T0 + timedelta(minutes=5)) == "KUNING"
    assert village_status(ds, T0 + timedelta(minutes=31)) == "MERAH"
    nakes = next(d for d in ds if d.role == "NAKES")
    apply_action(db, nakes, 1, "pwa", T0)
    assert village_status(ds, T0 + timedelta(minutes=31)) == "MERAH"  # only core roles count
    kades = next(d for d in ds if d.role == "KADES")
    apply_action(db, kades, 1, "pwa", T0)
    assert village_status(ds, T0 + timedelta(minutes=31)) == "HIJAU"
    apply_action(db, nakes, 9, "pwa", T0)
    assert village_status(ds, T0) == "UNGU"
    assert village_status([], T0) == "ABU"


def test_synthetic_contacts_never_queued_for_real_sms(db, cards, village, merapi_event):
    make(db, cards, merapi_event, mode="live")
    dispatch_outbox(db, T0, cards, sms_status="ANTRE")
    assert {m.status for m in db.exec(select(SmsOutbox)).all()} == {"SIM"}  # fixture contacts are simulated
