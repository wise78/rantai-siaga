"""The petugas page shows what needs doing now: real alerts, plus the newest running drill. Never ended drills."""

from datetime import timedelta

from app.domain.dashboard import petugas_view
from app.domain.delivery import create_alerts_and_deliveries
from app.domain.targeting import Target
from app.models import DrillRun, HazardEvent

from tests.conftest import T0

TARGET = [Target("34.04.17.2004", "KRB3", "x")]


def _drill(db, cards, n: int, ended: bool) -> DrillRun:
    run = DrillRun(scenario_id="s", started_at=T0 + timedelta(minutes=n), clock_factor=30.0,
                   ended_at=T0 + timedelta(minutes=n + 1) if ended else None)
    db.add(run)
    db.commit()
    event = HazardEvent(kind="VOLCANO_LEVEL", source_ref=f"MER:3:drill{n}", volcano_code="MER", level=3,
                        status_text="Level III (Siaga)", title=f"Latihan {n}", rekomendasi_asli="1. x",
                        fetched_at=T0, drill_run_id=run.id)
    db.add(event)
    db.commit()
    create_alerts_and_deliveries(db, event, TARGET, cards, T0 + timedelta(minutes=n), "demo")
    return run


def _view(db, cards, village):
    return petugas_view(db, village[0], T0 + timedelta(hours=1), cards)


def test_ended_drill_cards_are_hidden_but_counted(db, village, cards, merapi_event):
    create_alerts_and_deliveries(db, merapi_event, TARGET, cards, T0, "live")  # a real alert
    _drill(db, cards, 1, ended=True)
    view = _view(db, cards, village)
    assert [d["is_drill"] for d in view["deliveries"]] == [False]
    assert view["ended_drills"] == 1


def test_every_running_drill_stays_listed_newest_first(db, village, cards):
    # The staff link belongs to the contact, and simulated contacts are shared by drills: hiding a running drill
    # would send the person's confirmation to a different drill than the one whose dashboard they are watching.
    older = _drill(db, cards, 1, ended=False)
    newest = _drill(db, cards, 2, ended=False)
    view = _view(db, cards, village)
    assert [d["drill_run_id"] for d in view["deliveries"]] == [newest.id, older.id]
    assert all(d["drill_active"] for d in view["deliveries"])
    assert view["ended_drills"] == 0


def test_a_contact_with_only_ended_drills_gets_an_empty_list_and_the_count(db, village, cards):
    _drill(db, cards, 1, ended=True)
    _drill(db, cards, 2, ended=True)
    view = _view(db, cards, village)
    assert view["deliveries"] == []
    assert view["ended_drills"] == 2
