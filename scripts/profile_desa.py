"""Hazard profile per village from MAGMA public geospatial services (spec §6.2).

    uv run python scripts/profile_desa.py [--limit N]

- my-location (point-in-polygon) at 5 sample points per village -> krb (per volcano), gm_max, eq_class
- Banyumas: monthly landslide forecast (WMS GetFeatureInfo pmbgi:prakiraan_{Y}_{M}) at 3 points
Polite: <= 3 requests/second. Resumable: villages already in profiles.json are skipped.
"""

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.clock import SystemClock  # noqa: E402
from app.config import Settings  # noqa: E402
from app.db import init_db  # noqa: E402
from app.domain.geo import GM_ORDER, merge_samples, sample_points  # noqa: E402
from app.magma.client import MagmaClient, MagmaUnavailable  # noqa: E402
from app.magma.wms import feature_info, forecast_layer  # noqa: E402

DESA = ROOT / "data" / "desa"
OUT = ROOT / "data" / "profiles" / "profiles.json"
VOLCANOES = {"MERAPI": (-7.542, 110.442), "SLAMET": (-7.242, 109.208)}  # MAGMA volcano/list
DELAY_S = 0.34


def nearest_volcano(lat: float, lng: float) -> tuple[float, float]:
    return min(VOLCANOES.values(), key=lambda v: (v[0] - lat) ** 2 + (v[1] - lng) ** 2)


async def call(client: MagmaClient, coro_factory):
    for attempt in range(2):
        try:
            result = await coro_factory()
            await asyncio.sleep(DELAY_S)
            return result
        except MagmaUnavailable as exc:
            print(f"    retry ({exc})")
            await asyncio.sleep(5 * (attempt + 1))
    return None


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    profiles = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    engine = init_db(str(ROOT / "data" / "raw" / "profiling.db"))
    client = MagmaClient(Settings(magma_mode="live"), engine, SystemClock())
    now_wib = datetime.now(UTC) + timedelta(hours=7)
    layer = forecast_layer(now_wib.date())
    month = f"{now_wib.year}-{now_wib.month:02d}"
    done = 0

    for geojson in sorted(DESA.glob("*.geojson")):
        for feature in json.loads(geojson.read_text(encoding="utf-8"))["features"]:
            props = feature["properties"]
            kode = props["kode"]
            if kode in profiles:
                continue
            if args.limit and done >= args.limit:
                break
            lat, lng = props["centroid"]
            points = sample_points(feature["geometry"], kode, nearest_volcano(lat, lng), interior=3)
            samples = []
            for plat, plng in points:
                result = await call(client, lambda a=plat, b=plng: client.get(
                    "/api/public/geohazard/my-location", {"lat": f"{a:.6f}", "lng": f"{b:.6f}"}, auth=False))
                if result and isinstance(result.payload, dict) and result.payload.get("success"):
                    samples.append(result.payload["data"])
            profile = merge_samples(samples)
            profile["fetched_at"] = datetime.now(UTC).isoformat(timespec="seconds")
            profile["samples"] = len(samples)
            profile["gm_forecast"] = None
            if props["area"] == "banyumas":
                best = None
                for plat, plng in [points[0], *points[-2:]]:
                    props_list = await call(client, lambda a=plat, b=plng: feature_info(client, layer, a, b))
                    for p in props_list or []:
                        zona = p.get("zona_perki")
                        if zona in GM_ORDER and (best is None or GM_ORDER.index(zona) > GM_ORDER.index(best)):
                            best = zona
                profile["gm_forecast"] = {"month": month, "layer": layer, "zona_perki_max": best,
                                          "fetched_at": datetime.now(UTC).isoformat(timespec="seconds")}
            profiles[kode] = profile
            done += 1
            if done % 10 == 0:
                OUT.parent.mkdir(parents=True, exist_ok=True)
                OUT.write_text(json.dumps(profiles, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"{done} villages profiled (last {kode} {props['nama']}: {profile['krb']} "
                      f"gm={profile['gm_max']} fc={(profile['gm_forecast'] or {}).get('zona_perki_max')})")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(profiles, ensure_ascii=False, indent=1), encoding="utf-8")
    await client.aclose()
    print(f"done: {len(profiles)} villages in {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    asyncio.run(main())
