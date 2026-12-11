from datetime import timedelta

from app.channels.sms import format_sms, handle_inbound_sms, parse_reply, sms_segments
from app.domain.delivery import create_alerts_and_deliveries, dispatch_outbox
from app.domain.targeting import Target
from app.models import Delivery, SmsOutbox
from sqlmodel import select

from tests.conftest import T0

TARGET = [Target("34.04.17.2004", "KRB3", "x")]


def setup_deliveries(db, cards, event, drill=7):
    event.drill_run_id = drill
    create_alerts_and_deliveries(db, event, TARGET, cards, T0, delivery_mode="demo")
    dispatch_outbox(db, T0, cards)
    return db.exec(select(Delivery)).all()


def test_sms_contains_attribution_and_ref_and_le_3_segments(db, cards, village, merapi_event):
    d = setup_deliveries(db, cards, merapi_event, drill=0)[0]
    card = cards.select("volcano", 3, "KRB3", d.role)
    text = format_sms(d, card, merapi_event, "Kepuharjo", T0, is_drill=False)
    assert text.startswith("[RANTAI SIAGA] G.Merapi Level III (Siaga)")
    assert f"Desa Kepuharjo-{d.role}: Data & siapkan evakuasi kel. rentan." in text
    assert f"Balas 1=terima 2=proses 3=selesai 9=bantuan (ref {d.ref_code})." in text
    assert text.endswith("Sumber: MAGMA Indonesia, PVMBG 11/12 14:00. Bukan kanal resmi.")
    assert text.isascii() and sms_segments(text) <= 3


def test_parse_reply_variants():
    assert parse_reply(" 1 ") == (1, None)
    assert parse_reply("1 k7q") == (1, "K7Q")
    assert parse_reply("9") == (9, None)
    assert parse_reply("5") is None
    assert parse_reply("halo") is None


def test_reply_without_ref_applies_to_latest_open(db, cards, village, merapi_event):
    deliveries = setup_deliveries(db, cards, merapi_event)
    kades = next(d for d in deliveries if d.role == "KADES")
    phone = village[0].phone
    assert handle_inbound_sms(db, phone, "1", T0 + timedelta(minutes=1)) == "applied"
    db.refresh(kades)
    assert kades.state == "DITERIMA"


def test_reply_after_selesai_is_noop(db, cards, village, merapi_event):
    setup_deliveries(db, cards, merapi_event)
    phone = village[0].phone
    handle_inbound_sms(db, phone, "3", T0)
    assert handle_inbound_sms(db, phone, "1", T0 + timedelta(minutes=1)) == "ignored"


def test_unknown_ref_falls_back_to_latest_open(db, cards, village, merapi_event):
    setup_deliveries(db, cards, merapi_event)
    assert handle_inbound_sms(db, village[0].phone, "2 ZZZ", T0) == "applied"


def test_garbage_sends_one_usage_sms_per_10_min(db, cards, village, merapi_event):
    setup_deliveries(db, cards, merapi_event)
    phone = village[0].phone
    before = len(db.exec(select(SmsOutbox)).all())
    assert handle_inbound_sms(db, phone, "halo pak", T0) == "usage_sent"
    assert handle_inbound_sms(db, phone, "lagi", T0 + timedelta(minutes=5)) == "ignored"
    assert handle_inbound_sms(db, phone, "lagi", T0 + timedelta(minutes=11)) == "usage_sent"
    assert len(db.exec(select(SmsOutbox)).all()) == before + 2


def test_unknown_phone_ignored(db, cards, village, merapi_event):
    setup_deliveries(db, cards, merapi_event)
    assert handle_inbound_sms(db, "+62899", "1", T0) == "ignored"
