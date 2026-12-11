import json
from datetime import timedelta
from pathlib import Path

import pytest
from app.domain.dashboard import overview
from app.domain.delivery import dispatch_outbox
from app.domain.geo import DesaIndex
from app.domain.gladi import Scenario, expire_drills, from_event, start_drill, stop_drill
from app.domain.pipeline import Pipeline
from app.models import Alert, Delivery, DesaProfile, DrillRun, HazardEvent
from sqlmodel import select

from tests.conftest import T0

FX = Path(__file__).resolve().parents[1] / "fixtures" / "magma"  # pinned API examples, never re-recorded


def square(kode, x0, y0, area):
    ring = [[x0, y0], [x0 + .01, y0], [x0 + .01, y0 + .01], [x0, y0 + .01], [x0, y0]]
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": {"kode": kode, "nama": "Kepuharjo", "kecamatan": "K", "kabupaten": "B", "area": area,
                           "centroid": [y0 + .005, x0 + .005]}}


@pytest.fixture
def pipeline(db, cards, village):
    db.add(DesaProfile(kode="34.04.17.2004", krb=json.dumps({"MERAPI": 3, "ANAK KRAKATAU": 3})))
    db.commit()
    index = DesaIndex([square("34.04.17.2004", 110.44, -7.60, "merapi")])
    return Pipeline(index=index, cards=cards, names={"MER": "MERAPI", "KRA": "ANAK KRAKATAU"},
                    delivery_mode="demo")


def kra_scenario():
    return Scenario(id="kra", judul="Gladi KRA", steps=[{
        "kind": "VOLCANO_LEVEL", "volcano_code": "KRA", "list_fixture": "api_v2_volcano_list.json",
        "status_fixture": "api_v2_volcano_list_status-date.json", "var_fixture": "api_v2_volcano_var_KRA.json"}])


def test_scenario_uses_fixture_unchanged(db, pipeline):
    run = start_drill(db, kra_scenario(), pipeline, user_id=1, now=T0, fixtures=FX)
    event = db.exec(select(HazardEvent).where(HazardEvent.drill_run_id == run.id)).one()
    raw = json.loads((FX / "api_v2_volcano_var_KRA.json").read_text(encoding="utf-8"))
    assert event.rekomendasi_asli == raw["data"][0]["laporan_terakhir"]["rekomendasi"]
    assert event.status_text == "Level III (Siaga)"
    assert json.loads(event.extra)["replay"] is True


def test_drill_events_flagged_and_isolated(db, pipeline):
    a = start_drill(db, kra_scenario(), pipeline, user_id=1, now=T0, fixtures=FX)
    b = start_drill(db, kra_scenario(), pipeline, user_id=2, now=T0, fixtures=FX)
    dispatch_outbox(db, T0, pipeline.cards)
    assert a.id != b.id
    assert {d.drill_run_id for d in db.exec(select(Delivery)).all()} == {a.id, b.id}
    assert overview(db, a.id, T0)["kpi"]["villages_targeted"] == 1
    assert overview(db, 0, T0)["kpi"]["villages_targeted"] == 0


def test_drill_clock_factor(db, pipeline):
    run = start_drill(db, kra_scenario(), pipeline, user_id=1, now=T0, fixtures=FX)
    assert run.clock_factor == 30.0


def test_drill_auto_stop_30min_and_purge_24h(db, pipeline):
    run = start_drill(db, kra_scenario(), pipeline, user_id=1, now=T0, fixtures=FX)
    expire_drills(db, T0 + timedelta(minutes=31))
    assert db.get(DrillRun, run.id).ended_at is not None
    expire_drills(db, T0 + timedelta(hours=25))
    assert db.exec(select(HazardEvent).where(HazardEvent.drill_run_id == run.id)).all() == []
    assert db.exec(select(Alert).where(Alert.drill_run_id == run.id)).all() == []
    assert db.get(DrillRun, run.id).purged is True


def test_stop_drill(db, pipeline):
    run = start_drill(db, kra_scenario(), pipeline, user_id=1, now=T0, fixtures=FX)
    stop_drill(db, run.id, T0 + timedelta(minutes=2))
    assert db.get(DrillRun, run.id).ended_at is not None


def test_from_event_copies_real_event_as_drill(db, pipeline, merapi_event):
    run = from_event(db, merapi_event.id, pipeline, user_id=1, now=T0)
    copy = db.exec(select(HazardEvent).where(HazardEvent.drill_run_id == run.id)).one()
    assert copy.rekomendasi_asli == merapi_event.rekomendasi_asli
    assert copy.status_text == merapi_event.status_text
    assert db.exec(select(Alert).where(Alert.drill_run_id == run.id)).all()


def test_pipeline_real_event_demo_mode_holds_delivery(db, pipeline, merapi_event):
    pipeline.process(db, merapi_event, T0)
    assert {d.state for d in db.exec(select(Delivery)).all()} == {"SIAP_KIRIM_DEMO"}
