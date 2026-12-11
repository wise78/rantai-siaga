import json
from datetime import UTC, datetime

import pytest
from app.domain.geo import DesaIndex
from app.domain.targeting import target_villages
from app.models import HazardEvent

T0 = datetime(2026, 12, 11, tzinfo=UTC)
NAMES = {"MER": "MERAPI", "SLA": "SLAMET"}


def sq(kode, x0, y0, area, size=0.01):
    ring = [[x0, y0], [x0 + size, y0], [x0 + size, y0 + size], [x0, y0 + size], [x0, y0]]
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": {"kode": kode, "nama": f"Desa {kode}", "kecamatan": "K", "kabupaten": "Kab",
                           "area": area, "centroid": [y0 + size / 2, x0 + size / 2]}}


@pytest.fixture
def index():
    return DesaIndex([
        sq("M3", 110.44, -7.60, "merapi"), sq("M2", 110.45, -7.60, "merapi"), sq("M1", 110.46, -7.60, "merapi"),
        sq("M0", 110.50, -7.60, "merapi"), sq("HOST", 110.60, -7.60, "merapi"),
        sq("B1", 109.20, -7.40, "banyumas"), sq("B2", 109.21, -7.40, "banyumas"),
        sq("B3", 109.30, -7.40, "banyumas"),
    ])


PROFILES = {
    "M3": {"krb": {"MERAPI": 3}, "gm_max": "Rendah", "eq_class": "Kawasan Rawan Bencana Gempabumi Menengah"},
    "M2": {"krb": {"MERAPI": 2}, "gm_max": "Rendah", "eq_class": "Kawasan Rawan Bencana Gempabumi Rendah"},
    "M1": {"krb": {"MERAPI": 1}, "gm_max": None, "eq_class": None},
    "M0": {"krb": {}, "gm_max": None, "eq_class": None},
    "HOST": {"krb": {}, "gm_max": None, "eq_class": None},
    "B1": {"krb": {"SLAMET": 2}, "gm_max": "Tinggi", "eq_class": "Kawasan Rawan Bencana Gempabumi Tinggi",
           "gm_forecast": {"month": "2026-12", "zona_perki_max": "Tinggi"}},
    "B2": {"krb": {}, "gm_max": "Menengah", "eq_class": None,
           "gm_forecast": {"month": "2026-12", "zona_perki_max": "Menengah"}},
    "B3": {"krb": {}, "gm_max": "Rendah", "eq_class": None,
           "gm_forecast": {"month": "2026-12", "zona_perki_max": "Rendah"}},
}
PAIRS = {"M3": ["HOST"]}


def ev(**kw):
    base = {"fetched_at": T0, "source_ref": "x"}
    base.update(kw)
    return HazardEvent(**base)


def zones(targets):
    return {t.kode: t.zone for t in targets}


def run(index, event):
    return target_villages(event, index, PROFILES, PAIRS, NAMES)


def test_level3_targets_krb3_and_krb21(index):
    targets = run(index, ev(kind="VOLCANO_LEVEL", volcano_code="MER", level=3))
    assert zones(targets) == {"M3": "KRB3", "M2": "KRB2_1", "M1": "KRB2_1", "HOST": "PENERIMA"}
    reason = next(t.reason for t in targets if t.kode == "M3")
    assert reason == "Desa Anda memiliki wilayah di KRB III Gunung Merapi (5 titik sampel, MAGMA)"


def test_level1_targets_nothing(index):
    assert run(index, ev(kind="VOLCANO_LEVEL", volcano_code="MER", level=1)) == []


def test_ven_excludes_krb1(index):
    assert set(zones(run(index, ev(kind="VEN", volcano_code="MER", level=3)))) == {"M3", "M2", "HOST"}


def test_sister_village_gets_penerima(index):
    targets = run(index, ev(kind="VOLCANO_LEVEL", volcano_code="MER", level=4))
    host = next(t for t in targets if t.kode == "HOST")
    assert host.zone == "PENERIMA" and "Desa M3" in host.reason


def test_ground_movement_point_and_neighbors(index):
    targets = run(index, ev(kind="GROUND_MOVEMENT", lat=-7.395, lng=109.205))
    assert zones(targets) == {"B1": "GT_LOKASI", "B2": "GT_SEKITAR"}


def test_ground_movement_outside_area_empty(index):
    assert run(index, ev(kind="GROUND_MOVEMENT", lat=0.35, lng=99.19)) == []


def test_earthquake_distance_and_magnitude_threshold(index):
    near_big = ev(kind="EARTHQUAKE", lat=-8.0, lng=109.5, extra=json.dumps({"magnitude": 5.6}))
    near_small = ev(kind="EARTHQUAKE", lat=-8.0, lng=109.5, extra=json.dumps({"magnitude": 4.9}))
    far_big = ev(kind="EARTHQUAKE", lat=-7.08, lng=130.07, extra=json.dumps({"magnitude": 7.0}))
    assert zones(run(index, near_big)) == {"M3": "GEMPA", "B1": "GEMPA"}
    assert run(index, near_small) == [] and run(index, far_big) == []


def test_slamet_targets_banyumas_village_with_krb_slamet(index):
    assert zones(run(index, ev(kind="VOLCANO_LEVEL", volcano_code="SLA", level=3))) == {"B1": "KRB2_1"}


def test_forecast_targets_tinggi_menengah_only(index):
    targets = run(index, ev(kind="GM_FORECAST", source_ref="prakiraan_2026_12"))
    assert zones(targets) == {"B1": "GT_PRAKIRAAN", "B2": "GT_PRAKIRAAN"}
    assert "Tinggi" in next(t.reason for t in targets if t.kode == "B1")
