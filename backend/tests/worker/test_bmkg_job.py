"""BMKG job robustness: a broken or expired alert link must not stop the job for the other warnings."""

from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
import respx
from app.channels.bmkg import FEED_URL
from app.clock import FakeClock
from app.config import Settings
from app.db import init_db
from app.domain.geo import DesaIndex
from app.magma.client import MagmaClient
from app.models import BmkgWarning
from app.worker.jobs import job_bmkg_nowcast
from app.worker.runner import WorkerContext
from sqlmodel import Session, select

FX = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "bmkg"
ALERT = FX / "CJH20261211003_alert.xml"
T = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)


def ctx_for(tmp_path):
    settings = Settings(magma_mode="live", magma_token="t")
    engine = init_db(str(tmp_path / "b.db"))
    ring = [[109.10, -7.40], [109.20, -7.40], [109.20, -7.30], [109.10, -7.30], [109.10, -7.40]]
    index = DesaIndex([{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
                        "properties": {"kode": "33.02.06.2001", "nama": "X", "kecamatan": "Cilongok",
                                       "kabupaten": "Kabupaten Banyumas", "area": "banyumas", "centroid": [-7.35, 109.15]}}])
    clock = FakeClock(T)
    return WorkerContext(settings=settings, engine=engine, client=MagmaClient(settings, engine, clock), clock=clock,
                         jobs={}, index=index), engine


def feed_with(links: list[str]) -> bytes:
    items = "".join(f"<item><title>Hujan lebat di Jawa Tengah</title><link>{u}</link></item>" for u in links)
    return f'<?xml version="1.0"?><rss version="2.0"><channel>{items}</channel></rss>'.encode()


@respx.mock
async def test_one_broken_alert_link_does_not_stop_the_others(tmp_path):
    ctx, engine = ctx_for(tmp_path)
    broken = "https://www.bmkg.go.id/alerts/nowcast/id/CJH20261211001_alert.xml"
    good = "https://www.bmkg.go.id/alerts/nowcast/id/CJH20261211003_alert.xml"
    respx.get(FEED_URL).mock(return_value=httpx.Response(200, content=feed_with([broken, good])))
    respx.get(broken).mock(return_value=httpx.Response(404, content=b"<html>Not found</html>"))
    respx.get(good).mock(return_value=httpx.Response(200, content=ALERT.read_bytes()))

    await job_bmkg_nowcast(ctx)

    with Session(engine) as s:
        keys = {w.identifier for w in s.exec(select(BmkgWarning)).all()}
    assert keys == {"CJH20261211003_alert"}


@respx.mock
async def test_feed_error_is_reported_not_parsed(tmp_path):
    ctx, _ = ctx_for(tmp_path)
    respx.get(FEED_URL).mock(return_value=httpx.Response(503, content=b"<html>down</html>"))
    with pytest.raises(httpx.HTTPStatusError):
        await job_bmkg_nowcast(ctx)
