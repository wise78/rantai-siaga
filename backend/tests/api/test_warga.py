"""'Cek desa saya': a resident finds their village and sees official MAGMA data for it (no forecasting, no phones)."""

import json

from app.models import Bersaudara, Desa, DesaProfile
from app.paths import DESA_FILES
from sqlmodel import Session

from tests.api.conftest import CSRF
from tests.conftest import T0

KODE = "34.04.17.2004"  # Kepuharjo, Cangkringan (seeded by the env fixture)


def _profile(env, krb=None, **kw):
    with Session(env["engine"]) as s:
        s.add(DesaProfile(kode=KODE, krb=json.dumps(krb or {}), fetched_at=T0, **kw))
        s.commit()


def _point_inside(kode):
    for path in DESA_FILES:
        for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
            if f["properties"]["kode"] == kode:
                lat, lng = f["properties"]["centroid"]
                return lat, lng
    raise AssertionError(kode)


def test_search_by_village_name(env):
    rows = env["client"].get("/api/public/desa/cari", params={"q": "kepuh"}).json()
    assert [r["kode"] for r in rows] == [KODE]
    assert rows[0]["kecamatan"] == "Cangkringan"


def test_search_rejects_too_short_or_too_long_queries(env):
    assert env["client"].get("/api/public/desa/cari", params={"q": "k"}).status_code == 422
    assert env["client"].get("/api/public/desa/cari", params={"q": "x" * 41}).status_code == 422


def test_location_resolves_to_village_and_outside_is_404(env):
    lat, lng = _point_inside(KODE)
    resp = env["client"].post("/api/public/desa/lokasi", json={"lat": lat, "lng": lng}, headers=CSRF)
    assert resp.json()["kode"] == KODE
    far = env["client"].post("/api/public/desa/lokasi", json={"lat": -6.2, "lng": 106.8}, headers=CSRF)
    assert far.status_code == 404
    bad = env["client"].post("/api/public/desa/lokasi", json={"lat": 91, "lng": 400}, headers=CSRF)
    assert bad.status_code == 422


def test_village_view_shows_official_status_zone_and_attribution(env):
    _profile(env, {"MERAPI": 3}, gm_max="Rendah")
    data = env["client"].get(f"/api/public/desa/{KODE}").json()
    assert data["desa"]["nama"] == "Kepuharjo"
    assert data["krb"] == [{"code": "MER", "gunung": "Merapi", "krb": 3}]
    volcano = data["volcanoes"][0]
    assert volcano["code"] == "MER" and volcano["status_text"] == "Level III (Siaga)"
    assert "Sumber: MAGMA Indonesia, PVMBG" in data["profile_attribution"]
    assert "bukan kanal peringatan resmi PVMBG" in data["profile_attribution"]
    body = json.dumps(data).lower()
    assert "aman" not in body.replace("keamanan", "")  # rule 8.3: never declare a place safe
    assert "+62" not in body  # no phone numbers for the public


def test_village_view_names_sister_village(env):
    _profile(env, {"MERAPI": 3})
    with Session(env["engine"]) as s:
        s.add(Desa(kode="34.04.06.2001", nama="Sendangadi", kecamatan="Mlati", kabupaten="Kabupaten Sleman",
                   area="merapi", lat=-7.73, lng=110.36))
        s.add(Bersaudara(kode_asal=KODE, kode_penerima="34.04.06.2001", sumber_url="https://example.org"))
        s.commit()
    data = env["client"].get(f"/api/public/desa/{KODE}").json()
    assert [d["nama"] for d in data["bersaudara"]["penerima"]] == ["Sendangadi"]


def test_village_view_validates_code(env):
    assert env["client"].get("/api/public/desa/99.99.99.9999").status_code == 404
    assert env["client"].get("/api/public/desa/not-a-code").status_code == 422
