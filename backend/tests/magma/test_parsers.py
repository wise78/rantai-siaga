import json
import logging
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from app.magma.parsers import (
    parse_cap_feed,
    parse_earthquake,
    parse_ground_movement,
    parse_status_date,
    parse_var,
    parse_ven,
    parse_volcano_list,
)

FX = Path(__file__).resolve().parents[1] / "fixtures" / "magma"  # pinned API examples, never re-recorded


def load(name):
    return json.loads((FX / name).read_text(encoding="utf-8"))


def refs():
    return parse_volcano_list(load("api_v2_volcano_list.json"))


def test_volcano_list_keyed_by_code():
    r = refs()
    assert r["MER"].name == "Merapi"
    assert r["SLA"].name == "Slamet"
    assert r["MER"].lat == -7.542 and r["MER"].lng == 110.442


def test_status_name_maps_to_code_case_insensitive():
    payload = load("api_v2_volcano_list_status-date.json")
    statuses = parse_status_date(payload, refs())
    assert statuses["MER"].level == 3
    assert statuses["MER"].status_text == "Level III (Siaga)"
    assert statuses["LWK"].name == "Lewotobi Laki-laki"
    assert isinstance(statuses["MER"].since, date)


def test_status_name_normalisation():
    payload = {"latest": [{"level": 2, "status": "Level II (Waspada)",
                           "daftar_gunungapi": [{"name": "LEWOTOBI  laki laki", "date": "2026-01-02"}]}]}
    assert parse_status_date(payload, refs())["LWK"].status_text == "Level II (Waspada)"


def test_unknown_name_skipped(caplog):
    payload = {"latest": [{"level": 1, "status": "Level I (Normal)",
                           "daftar_gunungapi": [{"name": "Gunung Fiktif", "date": "2026-01-02"}]}]}
    with caplog.at_level(logging.WARNING):
        result = parse_status_date(payload, refs())
    assert result == {}
    assert "Gunung Fiktif" in caplog.text


def test_parse_var_keeps_rekomendasi_verbatim():
    payload = load("api_v2_volcano_var_KRA.json")
    report = parse_var(payload)
    raw = payload["data"][0]["laporan_terakhir"]["rekomendasi"]
    assert report.rekomendasi == raw
    assert "\r\n" in report.rekomendasi
    assert report.code == "KRA" and report.level == 2
    assert report.noticenumber == "202612042400"
    # 2026-12-04 24:00 WIB == 2026-12-04 17:00 UTC
    assert report.published_at == datetime(2026, 12, 4, 17, 0, tzinfo=UTC)


def test_parse_ven_iso_datetime_to_utc():
    ven = parse_ven(load("api_v2_volcano_ven_latest.json"))
    assert ven.code == "SMR"
    assert ven.published_at == datetime(2026, 12, 5, 5, 39, tzinfo=UTC)
    assert ven.tingkat_aktivitas == "Level III (Siaga)"
    assert ven.rekomendasi.startswith("Rekomendasi\n1.")


def test_parse_cap_feed_extracts_ven_uuid_and_volcano():
    entries = parse_cap_feed((FX / "api_public_cap_feed.xml").read_bytes())
    vens = [e for e in entries if e.kind == "ven"]
    vonas = [e for e in entries if e.kind == "vona"]
    assert vens and vonas
    assert vens[0].ref == "53a94152-5c52-4fcc-8883-4d65c6a57b8f"
    assert vens[0].volcano_name == "Ibu"
    assert vens[0].updated.tzinfo is not None


def test_ground_movement_null_rekomendasi_ok():
    items = load("api_v2_ground-movement_filter__city_id-_end_date-2026-07-13_page-1_province_id-_search-_start_date-2026-01-01.json")["data"]
    gm = parse_ground_movement(items[0])
    assert gm.rekomendasi is None
    assert gm.kabupaten == "KABUPATEN MAJALENGKA"
    assert gm.kelurahan == "MARGAMUKTI"
    assert (gm.lat, gm.lng) == (-7.016005, 108.281668)
    assert gm.published_at == datetime(2026, 4, 17, 20, 9, tzinfo=UTC)


def test_earthquake_fields():
    eq = parse_earthquake(load("api_v2_earthquake-tsunami_latest.json")["data"])
    assert eq.magnitude == 5.5
    assert (eq.lat, eq.lng) == (-7.08, 130.07)
    assert eq.published_at == datetime(2026, 11, 2, 0, 53, 11, tzinfo=UTC)  # 07:53:11 WIB
    assert eq.rekomendasi_html.startswith("1. Masyarakat")


def test_cap_feed_rejects_xml_entities():
    from defusedxml import EntitiesForbidden

    evil = b'<?xml version="1.0"?><!DOCTYPE f [<!ENTITY x "boom">]><feed xmlns="http://www.w3.org/2005/Atom">&x;</feed>'
    with pytest.raises(EntitiesForbidden):
        parse_cap_feed(evil)
