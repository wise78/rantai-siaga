import json
from datetime import UTC, datetime
from pathlib import Path

from app.channels.bmkg import match_kecamatan, parse_cap_alert, parse_nowcast_feed
from app.domain.attribution import attribution_sms
from app.domain.geo import DesaIndex
from app.domain.targeting import target_villages
from app.models import HazardEvent
from app.paths import DESA_FILES

FX = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "bmkg"


def test_parse_nowcast_fixture():
    items = parse_nowcast_feed((FX / "nowcast_feed.xml").read_bytes())
    jateng = [i for i in items if i.title.endswith("Jawa Tengah")]
    assert len(items) == 23 and jateng
    assert jateng[0].link.endswith("CJH20261211003_alert.xml")


def test_parse_cap_alert_fields():
    alert = parse_cap_alert((FX / "CJH20261211003_alert.xml").read_bytes())
    assert alert.identifier == "2.49.0.1.360.0.2026.12.11.11.33.003"
    assert alert.event == "Hujan Lebat dan Petir"
    assert alert.expires == datetime(2026, 12, 11, 11, 30, tzinfo=UTC)
    assert len(alert.polygons) == 53 and "CILONGOK" in alert.description


def test_match_by_area_name():
    alert = parse_cap_alert((FX / "CJH20261211003_alert.xml").read_bytes())
    index = DesaIndex.load(DESA_FILES)
    assert match_kecamatan(alert, index, area="banyumas") == {"Cilongok"}


def test_only_tinggi_menengah_targeted():
    index = DesaIndex.load(DESA_FILES)
    cilongok = [k for k, f in index.features.items() if f["properties"]["kecamatan"] == "Cilongok"]
    profiles = {k: {"krb": {}, "gm_max": None, "gm_forecast": {"month": "2026-12", "zona_perki_max": z}}
                for k, z in zip(cilongok, ["Tinggi", "Menengah", "Rendah"] * 10, strict=False)}
    event = HazardEvent(kind="BMKG_RAIN", source_ref="x", fetched_at=datetime.now(UTC),
                        extra=json.dumps({"kecamatan": ["Cilongok"]}))
    targets = target_villages(event, index, profiles, {}, {})
    expected = {k for k, p in profiles.items() if p["gm_forecast"]["zona_perki_max"] in ("Tinggi", "Menengah")}
    assert {t.kode for t in targets} == expected and all(t.zone == "GT_HUJAN" for t in targets)


def test_bmkg_card_has_both_attributions_and_disclaimer():
    text = attribution_sms(datetime(2026, 12, 11, 9, 20, tzinfo=UTC), source="BMKG")
    assert text == "Sumber: BMKG & MAGMA Indonesia, PVMBG 11/12 16:20. Bukan kanal resmi."


def test_gladi_hujan_banyumas_targets_cilongok(db, cards):
    from app.domain.gladi import load_scenarios, start_drill
    from app.domain.pipeline import Pipeline
    from app.models import Alert, Contact
    from app.paths import PROFILES
    from app.seed import load_reference_data
    from sqlmodel import select

    from tests.conftest import T0

    load_reference_data(db, DESA_FILES, PROFILES)
    db.commit()
    index = DesaIndex.load(DESA_FILES)
    kode = next(k for k, f in index.features.items() if f["properties"]["kecamatan"] == "Cilongok")
    db.add(Contact(kode_desa=kode, role="KADES", nama="Petugas Simulasi", phone="+62800", access_token_hash="h"))
    db.commit()
    pipeline = Pipeline(index=index, cards=cards, names={}, delivery_mode="demo")
    run = start_drill(db, load_scenarios()["hujan_banyumas"], pipeline, user_id=1, now=T0)
    alerts = db.exec(select(Alert).where(Alert.drill_run_id == run.id)).all()
    assert alerts and {a.zone for a in alerts} == {"GT_HUJAN"}
    assert {index.get(a.kode_desa)["kecamatan"] for a in alerts} == {"Cilongok"}
