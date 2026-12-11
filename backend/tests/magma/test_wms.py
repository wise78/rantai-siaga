from datetime import UTC, date, datetime

import httpx
import respx

from app.clock import FakeClock
from app.config import Settings
from app.db import init_db
from app.magma.client import MagmaClient
from app.magma.wms import feature_info, forecast_layer, tile_bbox_3857

WMS = "https://vsi.esdm.go.id/data/api/public/geohazard/map-layer/wms"


def test_tile_bbox_contains_point_and_pixel_in_range():
    import math

    (minx, miny, maxx, maxy), x, y = tile_bbox_3857(-7.394, 109.040)
    x_m = 6378137 * math.radians(109.040)
    y_m = 6378137 * math.log(math.tan(math.pi / 4 + math.radians(-7.394) / 2))
    assert minx < x_m < maxx and miny < y_m < maxy
    assert 0 <= x < 256 and 0 <= y < 256


def test_forecast_layer_name_no_leading_zero():
    assert forecast_layer(date(2026, 1, 5)) == "pmbgi:prakiraan_2026_1"
    assert forecast_layer(date(2026, 12, 1)) == "pmbgi:prakiraan_2026_12"


@respx.mock
async def test_feature_info_parses_zona_perki(tmp_path):
    route = respx.get(WMS).mock(return_value=httpx.Response(200, json={
        "type": "FeatureCollection",
        "features": [{"properties": {"unsur": "Menengah", "zona_perki": "Tinggi", "wilayah": "Jawa Tengah"}}],
    }))
    client = MagmaClient(Settings(magma_mode="live"), init_db(str(tmp_path / "t.db")),
                         FakeClock(datetime(2026, 12, 11, tzinfo=UTC)))

    props = await feature_info(client, "pmbgi:prakiraan_2026_12", -7.394, 109.040)

    assert props[0]["zona_perki"] == "Tinggi"
    q = route.calls.last.request.url.params
    assert q["request"] == "GetFeatureInfo" and q["query_layers"] == "pmbgi:prakiraan_2026_12"
    assert q["version"] == "1.1.1" and q["srs"] == "EPSG:3857" and q["info_format"] == "application/json"
    assert "Authorization" not in route.calls.last.request.headers
