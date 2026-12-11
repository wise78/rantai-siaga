import logging
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx
from app.clock import FakeClock
from app.config import Settings
from app.db import init_db
from app.magma.client import MagmaClient, MagmaUnavailable
from app.models import AuthState, MagmaSnapshot
from sqlmodel import Session, select

BASE = "https://vsi.esdm.go.id/data"
STATUS = "/api/v2/volcano/list/status-date"
LOGIN = "/api/login/stakeholder"
T0 = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)


@pytest.fixture
def engine(tmp_path):
    return init_db(str(tmp_path / "t.db"))


def live_settings(**kw):
    base = {"magma_mode": "live", "magma_base_url": BASE}
    base.update(kw)
    return Settings(**base)


def creds(**kw):
    return live_settings(magma_app_id="app-123", magma_secret_key="SeCrEt-XYZ", **kw)


def login_ok(router, token="tok-AAA"):
    return router.post(f"{BASE}{LOGIN}").mock(
        return_value=httpx.Response(200, json={"token": token, "type": "Bearer", "days_remaining": 3})
    )


@respx.mock
async def test_uses_env_token_without_login(engine):
    login = login_ok(respx)
    route = respx.get(f"{BASE}{STATUS}").mock(return_value=httpx.Response(200, json={"latest": []}))
    client = MagmaClient(live_settings(magma_token="env-TOKEN"), engine, FakeClock(T0))

    await client.get(STATUS)

    assert route.calls.last.request.headers["Authorization"] == "Bearer env-TOKEN"
    assert login.call_count == 0


@respx.mock
async def test_login_once_then_reuse(engine):
    login = login_ok(respx)
    route = respx.get(f"{BASE}{STATUS}").mock(return_value=httpx.Response(200, json={"latest": []}))
    client = MagmaClient(creds(), engine, FakeClock(T0))

    for _ in range(3):
        await client.get(STATUS)

    assert login.call_count == 1
    assert route.call_count == 3
    assert all(c.request.headers["Authorization"] == "Bearer tok-AAA" for c in route.calls)
    with Session(engine) as s:
        assert s.exec(select(AuthState)).one().token == "tok-AAA"


@respx.mock
async def test_login_guard_61_minutes_persists_across_instances(engine):
    respx.post(f"{BASE}{LOGIN}").mock(return_value=httpx.Response(500))
    respx.get(f"{BASE}{STATUS}").mock(return_value=httpx.Response(200, json={}))
    clock = FakeClock(T0)
    with pytest.raises(MagmaUnavailable):
        await MagmaClient(creds(), engine, clock).get(STATUS)  # attempt recorded, fails

    clock.advance(60 * 60)
    with pytest.raises(MagmaUnavailable) as exc:
        await MagmaClient(creds(), engine, clock).get(STATUS)  # new instance, same DB
    assert exc.value.reason == "login_guard"

    clock.advance(60)
    respx.post(f"{BASE}{LOGIN}").mock(return_value=httpx.Response(200, json={"token": "tok-B"}))
    result = await MagmaClient(creds(), engine, clock).get(STATUS)
    assert result.status == 200


@respx.mock
async def test_401_marks_token_invalid_no_relogin_within_guard(engine):
    login = login_ok(respx)
    route = respx.get(f"{BASE}{STATUS}").mock(return_value=httpx.Response(401))
    clock = FakeClock(T0)
    client = MagmaClient(creds(), engine, clock)

    with pytest.raises(MagmaUnavailable):
        await client.get(STATUS)
    assert client.token_state() == "invalid"

    calls_before = route.call_count + login.call_count
    clock.advance(30 * 60)
    with pytest.raises(MagmaUnavailable) as exc:
        await client.get(STATUS)
    assert exc.value.reason == "login_guard"
    assert route.call_count + login.call_count == calls_before


@respx.mock
async def test_429_sets_retry_after(engine):
    route = respx.get(f"{BASE}{STATUS}").mock(
        return_value=httpx.Response(429, headers={"Retry-After": "120"}, json={"message": "limit"})
    )
    clock = FakeClock(T0)
    client = MagmaClient(live_settings(magma_token="env-TOKEN"), engine, clock)

    with pytest.raises(MagmaUnavailable) as exc:
        await client.get(STATUS)
    assert exc.value.retry_at == T0 + timedelta(seconds=120)

    clock.advance(60)
    with pytest.raises(MagmaUnavailable) as exc2:
        await client.get(STATUS)
    assert exc2.value.reason == "retry_after"
    assert route.call_count == 1


@respx.mock
async def test_rate_limiter_50_per_minute_and_daily_cap(engine):
    respx.get(f"{BASE}{STATUS}").mock(return_value=httpx.Response(200, json={}))
    clock = FakeClock(datetime(2026, 12, 11, 23, 59, 0, tzinfo=UTC))
    client = MagmaClient(live_settings(magma_token="env-TOKEN"), engine, clock)

    for _ in range(50):
        await client.get(STATUS)
    with pytest.raises(MagmaUnavailable) as exc:
        await client.get(STATUS)
    assert exc.value.reason == "local_rate_limit"

    clock.advance(61)  # new minute, and a new UTC day
    await client.get(STATUS)
    with Session(engine) as s:
        state = s.exec(select(AuthState)).one()
        assert state.day_utc == "2026-12-12"
        assert state.requests_today == 1


@respx.mock
async def test_daily_cap_4000(engine):
    respx.get(f"{BASE}{STATUS}").mock(return_value=httpx.Response(200, json={}))
    client = MagmaClient(live_settings(magma_token="env-TOKEN"), engine, FakeClock(T0))
    with Session(engine) as s:
        state = client._state(s)
        state.day_utc, state.requests_today = "2026-12-11", 4000
        s.add(state)
        s.commit()

    with pytest.raises(MagmaUnavailable) as exc:
        await client.get(STATUS)
    assert exc.value.reason == "local_daily_cap"


@respx.mock
async def test_public_endpoint_skips_auth(engine):
    route = respx.get(f"{BASE}/api/public/cap/feed").mock(
        return_value=httpx.Response(200, text="<feed/>", headers={"Content-Type": "application/atom+xml"})
    )
    client = MagmaClient(live_settings(magma_token="env-TOKEN"), engine, FakeClock(T0))

    result = await client.get("/api/public/cap/feed", auth=False)

    assert "Authorization" not in route.calls.last.request.headers
    assert result.payload == "<feed/>"


@respx.mock
async def test_snapshot_row_written_with_sha256(engine):
    respx.get(f"{BASE}{STATUS}").mock(return_value=httpx.Response(200, json={"latest": [1]}))
    client = MagmaClient(live_settings(magma_token="env-TOKEN"), engine, FakeClock(T0))

    result = await client.get(STATUS, {"b": 2, "a": 1})

    with Session(engine) as s:
        snap = s.exec(select(MagmaSnapshot)).one()
    assert snap.endpoint == STATUS
    assert snap.params == '{"a": 1, "b": 2}'
    assert snap.sha256 == result.sha256 and len(snap.sha256) == 64
    assert snap.fetched_at.replace(tzinfo=UTC) == T0


@respx.mock
async def test_token_never_in_logs(engine, caplog):
    caplog.set_level(logging.DEBUG)
    login_ok(respx, token="tok-SENSITIVE-777")
    respx.get(f"{BASE}{STATUS}").mock(return_value=httpx.Response(200, json={}))
    client = MagmaClient(creds(), engine, FakeClock(T0))

    await client.get(STATUS)

    assert caplog.records, "expected httpx to log requests"
    assert "SeCrEt-XYZ" not in caplog.text
    assert "tok-SENSITIVE-777" not in caplog.text
