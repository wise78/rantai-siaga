import json
from datetime import UTC, datetime

import httpx
import pytest
import respx
from app.clock import FakeClock
from app.config import Settings
from app.db import init_db
from app.domain.geo import DesaIndex
from app.domain.ingest import ingest_forecast
from app.magma.client import MagmaClient
from app.models import DesaProfile, HazardEvent
from app.seed import load_reference_data
from app.worker.jobs import job_gm_forecast
from app.worker.runner import WorkerContext
from sqlmodel import Session, select

DEC = datetime(2026, 12, 11, 3, 0, tzinfo=UTC)
WMS = "https://vsi.esdm.go.id/data/api/public/geohazard/map-layer/wms"


def square(kode, x0, y0, size=0.01):
    ring = [[x0, y0], [x0 + size, y0], [x0 + size, y0 + size], [x0, y0 + size], [x0, y0]]
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": {"kode": kode, "nama": kode, "kecamatan": "K", "kabupaten": "Kabupaten Banyumas",
                           "area": "banyumas", "centroid": [y0 + size / 2, x0 + size / 2]}}


@pytest.fixture
def setup(tmp_path):
    geo = tmp_path / "banyumas.geojson"
    geo.write_text(json.dumps({"type": "FeatureCollection",
                               "features": [square("B1", 109.20, -7.40), square("B2", 109.21, -7.40)]}),
                   encoding="utf-8")
    profiles = tmp_path / "profiles.json"
    engine = init_db(str(tmp_path / "t.db"))
    return engine, geo, profiles


def make_ctx(engine, geo, clock):
    settings = Settings(magma_mode="live")
    return WorkerContext(settings=settings, engine=engine, client=MagmaClient(settings, engine, clock),
                         clock=clock, jobs={}, index=DesaIndex.load([geo]))


def write_profiles(path, month, zona):
    data = {k: {"krb": {}, "krb_by_sample": [], "gm_max": "Menengah", "eq_class": None,
                "fetched_at": "2026-12-01T00:00:00+00:00",
                "gm_forecast": {"month": month, "zona_perki_max": zona, "fetched_at": "2026-12-01T00:00:00+00:00"}}
            for k in ("B1", "B2")}
    path.write_text(json.dumps(data), encoding="utf-8")


def test_load_reference_data_creates_rows(setup):
    engine, geo, profiles = setup
    write_profiles(profiles, "2026-12", "Tinggi")
    with Session(engine) as s:
        load_reference_data(s, [geo], profiles)
        s.commit()
        assert json.loads(s.get(DesaProfile, "B1").gm_forecast)["zona_perki_max"] == "Tinggi"


def test_forecast_event_once_per_month(setup):
    engine, *_ = setup
    with Session(engine) as s:
        first = ingest_forecast(s, "2026-12", {"B1": "Tinggi", "B2": None}, DEC)
        second = ingest_forecast(s, "2026-12", {"B1": "Tinggi"}, DEC)
        assert first is not None and second is None
        assert first.source_ref == "prakiraan_2026_12"
        assert first.status_text == "Prakiraan gerakan tanah Desember 2026"


@respx.mock
async def test_forecast_not_refetched_same_month(setup):
    engine, geo, profiles = setup
    write_profiles(profiles, "2026-12", "Tinggi")
    with Session(engine) as s:
        load_reference_data(s, [geo], profiles)
        s.commit()
    route = respx.get(WMS).mock(return_value=httpx.Response(200, json={"features": []}))

    ctx = make_ctx(engine, geo, FakeClock(DEC))
    await job_gm_forecast(ctx)
    await job_gm_forecast(ctx)

    assert route.call_count == 0
    with Session(engine) as s:
        events = s.exec(select(HazardEvent).where(HazardEvent.kind == "GM_FORECAST")).all()
    assert len(events) == 1


@respx.mock
async def test_missing_layer_keeps_previous_and_marks_stale(setup):
    engine, geo, profiles = setup
    write_profiles(profiles, "2026-11", "Tinggi")
    with Session(engine) as s:
        load_reference_data(s, [geo], profiles)
        s.commit()
    respx.get(WMS).mock(return_value=httpx.Response(200, json={"features": []}))

    await job_gm_forecast(make_ctx(engine, geo, FakeClock(DEC)))

    with Session(engine) as s:
        forecast = json.loads(s.get(DesaProfile, "B1").gm_forecast)
        events = s.exec(select(HazardEvent).where(HazardEvent.kind == "GM_FORECAST")).all()
    assert forecast["month"] == "2026-11" and forecast["zona_perki_max"] == "Tinggi"
    assert forecast["stale"] is True
    assert events == []


@respx.mock
async def test_new_month_fetched_and_event_created(setup):
    engine, geo, profiles = setup
    write_profiles(profiles, "2026-11", "Rendah")
    with Session(engine) as s:
        load_reference_data(s, [geo], profiles)
        s.commit()
    respx.get(WMS).mock(return_value=httpx.Response(
        200, json={"features": [{"properties": {"zona_perki": "Tinggi"}}]}))

    await job_gm_forecast(make_ctx(engine, geo, FakeClock(DEC)))

    with Session(engine) as s:
        forecast = json.loads(s.get(DesaProfile, "B2").gm_forecast)
        events = s.exec(select(HazardEvent).where(HazardEvent.kind == "GM_FORECAST")).all()
    assert forecast["month"] == "2026-12" and forecast["zona_perki_max"] == "Tinggi"
    assert len(events) == 1
