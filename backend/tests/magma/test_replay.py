from datetime import UTC, datetime

import pytest

from app.clock import FakeClock
from app.config import Settings
from app.db import init_db
from app.magma.client import MagmaClient, MagmaUnavailable
from app.magma.replay import ReplayTransport, fixture_slug


def test_fixture_slug_sorts_query_and_flattens_path():
    assert fixture_slug("/api/v2/volcano/var/MER", {}) == "api_v2_volcano_var_MER"
    assert (
        fixture_slug("/api/v2/ground-movement/filter", {"page": 1, "city_id": "3302"})
        == "api_v2_ground-movement_filter__city_id-3302_page-1"
    )


async def test_replay_serves_fixture_and_404s_unknown(tmp_path):
    fixtures = tmp_path / "fx"
    fixtures.mkdir()
    (fixtures / "api_v2_volcano_var_MER.json").write_text('{"data": [1]}', encoding="utf-8")
    (fixtures / "api_public_cap_feed.xml").write_text("<feed/>", encoding="utf-8")
    engine = init_db(str(tmp_path / "t.db"))
    client = MagmaClient(
        Settings(magma_mode="replay"), engine, FakeClock(datetime(2026, 12, 11, tzinfo=UTC)),
        transport=ReplayTransport(fixtures),
    )

    assert (await client.get("/api/v2/volcano/var/MER")).payload == {"data": [1]}
    assert (await client.get("/api/public/cap/feed", auth=False)).payload == "<feed/>"
    with pytest.raises(MagmaUnavailable) as exc:
        await client.get("/api/v2/volcano/var/XXX")
    assert exc.value.reason == "http_404"
