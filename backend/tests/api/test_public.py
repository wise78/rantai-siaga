from datetime import timedelta


def test_public_status_includes_attribution_and_stale_flag(env):
    c = env["client"]
    c.app.state.ctx.settings = env["settings"].model_copy(update={"magma_mode": "live"})
    data = c.get("/api/public/status").json()
    mer = next(v for v in data["volcanoes"] if v["code"] == "MER")
    assert mer["stale"] is False
    assert mer["attribution"].startswith("Sumber: MAGMA Indonesia, PVMBG")
    assert "bukan kanal peringatan resmi PVMBG" in mer["attribution"]
    env["clock"].advance(timedelta(minutes=31).total_seconds())
    mer = next(v for v in c.get("/api/public/status").json()["volcanoes"] if v["code"] == "MER")
    assert mer["stale"] is True


def test_public_status_text_verbatim_from_snapshot(env):
    mer = next(v for v in env["client"].get("/api/public/status").json()["volcanoes"] if v["code"] == "MER")
    assert mer["status_text"] == "Level III (Siaga)"
    assert mer["rekomendasi"] == "1. Asli\r\n2. Dua"


def test_replay_mode_never_presented_as_current(env):
    data = env["client"].get("/api/public/status").json()
    assert data["replay"] is True
    assert all(v["stale"] for v in data["volcanoes"])


def test_public_status_has_glossary(env):
    glossary = env["client"].get("/api/public/status").json()["glossary"]
    assert len(glossary["level"]) == 4 and glossary["sumber"].startswith("Permen ESDM")


def _snapshot(env, endpoint, payload):
    import json

    from app.models import MagmaSnapshot
    from sqlmodel import Session

    from tests.conftest import T0

    with Session(env["engine"]) as s:
        s.add(MagmaSnapshot(endpoint=endpoint, payload=json.dumps(payload), sha256=str(abs(hash(endpoint + str(payload)))),
                            fetched_at=T0))
        s.commit()


def test_public_status_has_no_terbaru_items_before_anything_is_fetched(env):
    assert env["client"].get("/api/public/status").json()["terbaru"] == {"gempa": None, "gerakan_tanah": [], "ven": []}


def test_public_status_shows_latest_earthquake_landslide_and_eruption_from_stored_magma_data(env):
    _snapshot(env, "/api/v2/earthquake-tsunami/latest", {"data": {
        "id": "eq1", "judul": "ANALISIS GEOLOGI KEJADIAN GEMPA BUMI DI 98 KM BARATDAYA MELONGUANE-SULUT",
        "rekomendasi": '<p class="x">1. Masyarakat diimbau <b>tenang</b></p><p>2. Ikuti informasi BMKG</p>',
        "local_datetime": "2026-11-22 14:54:39", "time_zone": "WIB", "magnitude": "5.4", "kedalaman": "10.0",
        "latitude": "3.12", "longitude": "126.57", "lokasi": "MELONGUANE-SULUT", "berpotensi_tsunami": "False",
        "share": {"url": "https://magma.esdm.go.id/earthquake/event-study/eq1/detail"}}})
    _snapshot(env, "/api/v2/ground-movement", {"data": [
        {"id": "g1", "judul": "Laporan A", "iso_datetime": "2026-11-20T10:00:00+07:00", "latitude": "1", "longitude": "99",
         "kabupaten_kota": "KABUPATEN X", "kecamatan": "K1", "kelurahan": "L1", "provinsi": "SUMUT", "rekomendasi": "Rekom A"},
        {"id": "g2", "judul": "Laporan B", "iso_datetime": "2026-11-25T10:00:00+07:00", "latitude": "1", "longitude": "99",
         "kabupaten_kota": "KABUPATEN Y", "kecamatan": "K2", "kelurahan": "L2", "provinsi": "SUMUT", "rekomendasi": "Rekom B"}]})
    _snapshot(env, "/api/v2/volcano/ven/v1", {"data": {
        "id": "v1", "code_ga": "SMR", "nama_gunung_api": "Semeru", "iso_datetime": "2026-12-11T11:29:00Z",
        "tingkat_aktivitas": "Level III (Siaga)", "rekomendasi": "1. Jauhi sektor tenggara",
        "deskripsi": {"visual": "Terjadi erupsi"}}})
    t = env["client"].get("/api/public/status").json()["terbaru"]
    assert t["gempa"]["magnitude"] == 5.4 and t["gempa"]["lokasi"] == "MELONGUANE-SULUT"
    assert t["gempa"]["rekomendasi"] == "1. Masyarakat diimbau tenang\n2. Ikuti informasi BMKG"  # tags removed, text kept
    assert t["gempa"]["url"].startswith("https://magma.esdm.go.id/")
    assert t["gempa"]["stale"] is True  # replay mode is never presented as current (rule 8.4)
    assert t["gempa"]["attribution"].startswith("Sumber: MAGMA Indonesia, PVMBG") and "bukan kanal" in t["gempa"]["attribution"]
    assert [g["judul"] for g in t["gerakan_tanah"]] == ["Laporan B", "Laporan A"]  # newest first
    assert t["ven"][0]["gunung"] == "Semeru" and t["ven"][0]["status_text"] == "Level III (Siaga)"


def test_desa_zona_gives_the_map_its_colours(env):
    import json

    from app.models import DesaProfile
    from sqlmodel import Session

    with Session(env["engine"]) as s:
        s.add(DesaProfile(kode="34.04.17.2004", krb=json.dumps({"Merapi": 3}), gm_max="Rendah"))
        s.commit()
    zona = env["client"].get("/api/public/desa-zona").json()
    assert zona["34.04.17.2004"] == {"area": "merapi", "krb": 3, "forecast": None}
