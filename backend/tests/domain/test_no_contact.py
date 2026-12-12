"""A village with an alert but nobody registered to receive the card is not 'held by demo mode' and not 'unreached'."""

from app.domain.dashboard import event_report, overview
from app.domain.delivery import create_alerts_and_deliveries
from app.domain.targeting import Target
from app.models import Desa

from tests.conftest import T0

WITH_CONTACTS = Target("34.04.17.2004", "KRB3", "x")
WITHOUT = Target("34.04.17.2005", "KRB3", "x")


def _two_villages(db, village, merapi_event, cards):
    db.add(Desa(kode=WITHOUT.kode, nama="Tanpa Kontak", kecamatan="Cangkringan", kabupaten="Kabupaten Sleman",
                area="merapi", lat=-7.61, lng=110.46))
    db.commit()
    create_alerts_and_deliveries(db, merapi_event, [WITH_CONTACTS, WITHOUT], cards, T0, "demo")  # real event, demo mode
    db.commit()


def test_overview_tells_no_contact_apart_from_demo_hold(db, village, merapi_event, cards):
    _two_villages(db, village, merapi_event, cards)
    ov = overview(db, 0, T0)
    rows = {v["kode"]: v for v in ov["villages"]}
    assert rows[WITH_CONTACTS.kode]["status"] == "ABU" and rows[WITH_CONTACTS.kode]["demo_hold"]
    assert rows[WITHOUT.kode]["status"] == "TANPA_KONTAK" and rows[WITHOUT.kode]["no_contact"]
    assert not rows[WITHOUT.kode]["demo_hold"] and not rows[WITH_CONTACTS.kode]["no_contact"]
    assert ov["kpi"]["villages_targeted"] == 0  # neither can be reached, so neither is a target with 0% reached


def test_report_leaves_no_contact_villages_out_of_the_reach_denominator(db, village, merapi_event, cards):
    _two_villages(db, village, merapi_event, cards)
    metrics = event_report(db, merapi_event.id)["metrics"]
    assert metrics["villages"] == 0
    assert metrics["demo_held"] == 1
    assert metrics["no_contact"] == 1
