import json
from datetime import timedelta
from pathlib import Path

from app.domain.dashboard import event_report
from app.domain.delivery import apply_action, create_alerts_and_deliveries, dispatch_outbox
from app.domain.targeting import Target
from app.domain.toa import toa_script
from app.models import Delivery
from sqlmodel import select

from tests.conftest import T0

DATA = Path(__file__).resolve().parents[3] / "data"


def test_toa_contains_verbatim_status_and_rekomendasi_and_attribution(cards, merapi_event):
    card = cards.select("volcano", 3, "KRB3", "TAKMIR")
    text = toa_script(merapi_event, card, "Kepuharjo", T0)
    assert text.startswith("Perhatian, perhatian.")
    assert "Level III (Siaga)" in text and "1. Rekomendasi asli" in text
    assert all(a in text for a in card.aksi)
    assert "MAGMA Indonesia, PVMBG" in text and "bukan kanal peringatan resmi" in text


def test_report_metrics_median_p90(db, cards, village, merapi_event):
    create_alerts_and_deliveries(db, merapi_event, [Target("34.04.17.2004", "KRB3", "x")], cards, T0, "live")
    dispatch_outbox(db, T0, cards)
    kades = next(d for d in db.exec(select(Delivery)).all() if d.role == "KADES")
    apply_action(db, kades, 1, "pwa", T0 + timedelta(minutes=3))
    report = event_report(db, merapi_event.id)
    assert report["metrics"]["villages"] == 1 and report["metrics"]["reached_pct"] == 100
    assert report["metrics"]["median_ack_s"] == 180 and report["metrics"]["p90_ack_s"] == 180
    kinds = [t["what"] for t in report["timeline"]]
    assert kinds[0].startswith("MAGMA") and any("Diterima" in k for k in kinds)


def test_report_timeline_is_not_cut_short_on_a_large_event(db, cards, village, merapi_event):
    # 600 villages are set; only the first has contacts. The late confirmation must still be in the report.
    targets = [Target("34.04.17.2004", "KRB3", "x")] + [Target(f"99.99.99.{n:04d}", "KRB3", "x") for n in range(600)]
    create_alerts_and_deliveries(db, merapi_event, targets, cards, T0, "live")
    dispatch_outbox(db, T0, cards)
    kades = next(d for d in db.exec(select(Delivery)).all() if d.role == "KADES")
    apply_action(db, kades, 1, "pwa", T0 + timedelta(minutes=3))
    timeline = event_report(db, merapi_event.id)["timeline"]
    assert len(timeline) > 500
    assert any("Diterima" in t["what"] for t in timeline)


def test_bersaudara_pairs_have_source_url():
    pairs = json.loads((DATA / "desa" / "bersaudara.json").read_text(encoding="utf-8"))
    assert len(pairs) >= 30 and all(p["sumber_url"].startswith("https://") for p in pairs)


def test_glossary_has_four_official_levels():
    import yaml

    g = yaml.safe_load((DATA / "glossary.yaml").read_text(encoding="utf-8"))
    assert [x["nama"] for x in g["level"]] == ["Level I (Normal)", "Level II (Waspada)", "Level III (Siaga)",
                                               "Level IV (Awas)"]
    assert g["sumber"].startswith("Permen ESDM No. 15 Tahun 2011")
