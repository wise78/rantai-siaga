"""MAGMA public WMS (GetFeatureInfo) — used for the monthly landslide forecast per village.

Committee guidance: public, no token; layer names need the workspace; no bulk tile pulling.
"""

import math
from datetime import date

from app.magma.client import MagmaClient

WMS_PATH = "/api/public/geohazard/map-layer/wms"
EARTH_RADIUS = 6378137.0
TILE = 256


def forecast_layer(month: date) -> str:
    return f"pmbgi:prakiraan_{month.year}_{month.month}"


def tile_bbox_3857(lat: float, lng: float, z: int = 14) -> tuple[tuple[float, float, float, float], int, int]:
    n = 2**z
    xt = (lng + 180.0) / 360.0 * n
    lat_r = math.radians(lat)
    yt = (1.0 - math.log(math.tan(lat_r) + 1.0 / math.cos(lat_r)) / math.pi) / 2.0 * n
    tx, ty = int(xt), int(yt)
    size = 2 * math.pi * EARTH_RADIUS / n
    origin = math.pi * EARTH_RADIUS
    minx = -origin + tx * size
    maxy = origin - ty * size
    bbox = (minx, maxy - size, minx + size, maxy)
    return bbox, int((xt - tx) * TILE), int((yt - ty) * TILE)


async def feature_info(client: MagmaClient, layer: str, lat: float, lng: float) -> list[dict]:
    (minx, miny, maxx, maxy), x, y = tile_bbox_3857(lat, lng)
    params = {
        "service": "WMS", "version": "1.1.1", "request": "GetFeatureInfo",
        "layers": layer, "query_layers": layer, "styles": "", "srs": "EPSG:3857",
        "bbox": f"{minx},{miny},{maxx},{maxy}", "width": TILE, "height": TILE,
        "x": x, "y": y, "info_format": "application/json",
    }
    result = await client.get(WMS_PATH, params, auth=False)
    payload = result.payload if isinstance(result.payload, dict) else {}
    return [feature.get("properties", {}) for feature in payload.get("features", [])]
