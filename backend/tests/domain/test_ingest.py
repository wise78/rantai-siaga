from datetime import UTC, date, datetime, timedelta

import pytest
from app.db import init_db
from app.domain.ingest import emit, ingest_status, ingest_ven
from app.magma.parsers import StatusEntry, VarReport, Ven
from app.models import EventsSeq, HazardEvent, VolcanoStatus
from sqlmodel import Session, select

T0 = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)


@pytest.fixture
def s(tmp_path):
    with Session(init_db(str(tmp_path / "t.db"))) as session:
        yield session


def status(level, text):
    return {"MER": StatusEntry("MER", "Merapi", level, text, date(2026, 12, 1))}


def var(level):
    return {"MER": VarReport("MER", "Merapi", level, "202612110600", T0, "1. Rekomendasi asli\r\n2. Dua", "v")}


def events(s):
    return s.exec(select(HazardEvent)).all()


def test_first_seen_status_sets_baseline_no_event(s):
    assert ingest_status(s, status(3, "Level III (Siaga)"), var(3), T0) == []
    row = s.get(VolcanoStatus, "MER")
    assert row.level == 3 and row.status_text == "Level III (Siaga)" and row.event_level == 3


def test_level_change_creates_event_once(s):
    ingest_status(s, status(2, "Level II (Waspada)"), var(2), T0)
    created = ingest_status(s, status(3, "Level III (Siaga)"), var(3), T0 + timedelta(minutes=5))
    again = ingest_status(s, status(3, "Level III (Siaga)"), var(3), T0 + timedelta(minutes=10))

    assert len(created) == 1 and again == []
    event = created[0]
    assert event.kind == "VOLCANO_LEVEL" and event.level == 3
    assert event.status_text == "Level III (Siaga)"
    assert event.rekomendasi_asli == "1. Rekomendasi asli\r\n2. Dua"
    assert len(events(s)) == 1


def test_level_change_held_when_var_disagrees_then_released_after_30_min(s):
    ingest_status(s, status(2, "Level II (Waspada)"), var(2), T0)
    held = ingest_status(s, status(3, "Level III (Siaga)"), var(2), T0 + timedelta(minutes=5))
    row = s.get(VolcanoStatus, "MER")
    assert held == [] and row.consistency_hold is True
    assert row.status_text == "Level III (Siaga)"  # display follows the canonical source immediately

    still = ingest_status(s, status(3, "Level III (Siaga)"), var(2), T0 + timedelta(minutes=20))
    released = ingest_status(s, status(3, "Level III (Siaga)"), var(2), T0 + timedelta(minutes=36))
    assert still == [] and len(released) == 1
    assert s.get(VolcanoStatus, "MER").consistency_hold is False


def test_ven_idempotent(s):
    ven = Ven("uuid-1", "MER", "Merapi", T0, "Level III (Siaga)", "Rekomendasi\n1. Jauhi", "visual")
    first = ingest_ven(s, ven, T0)
    second = ingest_ven(s, ven, T0 + timedelta(minutes=1))
    assert first is not None and first.level == 3 and second is None
    assert len(events(s)) == 1


def test_emit_appends_sequence(s):
    emit(s, "event", {"id": 1})
    emit(s, "event", {"id": 2})
    s.commit()
    rows = s.exec(select(EventsSeq).order_by(EventsSeq.seq)).all()
    assert [r.seq for r in rows] == [1, 2]
