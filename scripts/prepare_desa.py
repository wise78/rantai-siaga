"""Build data/desa/{merapi,banyumas}.geojson from cahyadsn/wilayah_boundaries (MIT).

    uv run python scripts/prepare_desa.py [--kab 33.04=banjarnegara ...]

Merapi: villages of Sleman, Magelang, Boyolali, Klaten within 20 km of the Merapi summit.
Banyumas: all villages. Extra kabupaten (e.g. for a Gladi event at its original location) via --kab.
"""

import argparse
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import yaml
from app.geodata import min_distance_km, parse_boundary_rows, parse_names, resolve_pairs, row_to_feature

RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "desa"
BOUNDARY_URL = "https://raw.githubusercontent.com/cahyadsn/wilayah_boundaries/main/db/kel/{prov}/wilayah_boundaries_kel_{kab}.sql"
NAMES_URL = "https://raw.githubusercontent.com/cahyadsn/wilayah/master/db/wilayah.sql"
MERAPI = (-7.542, 110.442)  # from MAGMA volcano/list (MER)
MERAPI_RADIUS_KM = 20.0
DEFAULT_KAB = {"34.04": "merapi", "33.08": "merapi", "33.09": "merapi", "33.10": "merapi", "33.02": "banyumas"}


def download(url: str, target: Path) -> str:
    if not target.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        resp = httpx.get(url, timeout=120, follow_redirects=True)
        resp.raise_for_status()
        target.write_bytes(resp.content)
        print(f"downloaded {target.name} ({len(resp.content) // 1024} KB)")
    return target.read_text(encoding="utf-8")


def round_coords(obj):
    if isinstance(obj, list):
        return [round_coords(x) for x in obj] if obj and isinstance(obj[0], list) else [round(v, 5) for v in obj]
    return obj


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kab", action="append", default=[], help="extra kabupaten, e.g. 33.04=banjarnegara")
    args = parser.parse_args()
    kabs = dict(DEFAULT_KAB)
    for item in args.kab:
        code, area = item.split("=")
        kabs[code] = area

    names = parse_names(download(NAMES_URL, RAW / "wilayah.sql"))
    rows_by_kab = {}
    lookup = {}
    for kab in kabs:
        prov = kab.split(".")[0]
        rows_by_kab[kab] = parse_boundary_rows(download(BOUNDARY_URL.format(prov=prov, kab=kab), RAW / f"kel_{kab}.sql"))
        for row in rows_by_kab[kab]:
            lookup[(kab, names.get(row[0][:8], "").lower(), row[1].lower())] = row[0]
    spec = yaml.safe_load((OUT / "bersaudara.yaml").read_text(encoding="utf-8"))
    pairs, unresolved = resolve_pairs(spec, lookup)
    sister_codes = {p["kode_asal"] for p in pairs} | {p["kode_penerima"] for p in pairs}
    (OUT / "bersaudara.json").write_text(json.dumps(pairs, indent=1), encoding="utf-8")
    print(f"desa bersaudara: {len(pairs)} pairs resolved, unresolved names: {unresolved}")
    by_area: dict[str, list[dict]] = {}
    for kab, area in kabs.items():
        kept = 0
        for row in rows_by_kab[kab]:
            kec_code = row[0][:8]
            feature = row_to_feature(row, kecamatan=names.get(kec_code, kec_code),
                                     kabupaten=names.get(kab, kab), area=area)
            if area == "merapi" and row[0] not in sister_codes \
                    and min_distance_km(feature["geometry"], *MERAPI) > MERAPI_RADIUS_KM:
                continue
            feature["geometry"]["coordinates"] = round_coords(feature["geometry"]["coordinates"])
            by_area.setdefault(area, []).append(feature)
            kept += 1
        print(f"{kab} {names.get(kab, '')}: {kept} villages kept ({area})")

    OUT.mkdir(parents=True, exist_ok=True)
    for area, features in by_area.items():
        path = OUT / f"{area}.geojson"
        path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}: {len(features)} villages")


if __name__ == "__main__":
    main()
