"""The single MAGMA API client (spec §6.1).

Guarantees, all persisted in the `auth_state` row so they survive restarts:
- login at most once per 61 minutes (committee limit: 1 login/hour per credential);
- local caps of 50 requests/minute and 4,000/day for `/api/v2` (daily reset 00:00 UTC);
- 429 `Retry-After` is honoured: no request is sent before `retry_at`;
- a 401/403 marks the token invalid instead of retrying in a loop.
The token and secret are registered with a log filter so they never reach logs.
"""

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import httpx
from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from app.clock import Clock, as_utc
from app.config import Settings
from app.db import session
from app.models import AuthState, MagmaSnapshot

log = logging.getLogger("app.magma.client")

LOGIN_PATH = "/api/login/stakeholder"
LOGIN_GUARD = timedelta(minutes=61)
PER_MINUTE = 50
PER_DAY = 4000
DEFAULT_FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "magma"


class MagmaUnavailable(Exception):
    def __init__(self, reason: str, retry_at: datetime | None = None, detail: str = "") -> None:
        super().__init__(f"{reason}{': ' + detail if detail else ''}")
        self.reason = reason
        self.retry_at = retry_at


@dataclass
class MagmaResult:
    payload: Any
    raw: bytes
    fetched_at: datetime
    sha256: str
    status: int


# --- secret redaction -------------------------------------------------------------------------
_SECRETS: set[str] = set()


class _Redactor(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not _SECRETS:
            return True
        message = record.getMessage()
        if any(secret in message for secret in _SECRETS):
            for secret in _SECRETS:
                message = message.replace(secret, "***")
            record.msg, record.args = message, ()
        return True


_REDACTOR = _Redactor()
for _name in ("httpx", "httpcore", "app.magma.client"):
    logging.getLogger(_name).addFilter(_REDACTOR)


def register_secret(value: str | None) -> None:
    from urllib.parse import quote, quote_plus

    if value and len(value) >= 6:
        _SECRETS.update({value, quote(value, safe=""), quote_plus(value)})


logging.getLogger("httpx").setLevel(logging.WARNING)  # request URLs (login query) never reach INFO logs


# --- client -----------------------------------------------------------------------------------
class MagmaClient:
    def __init__(
        self,
        settings: Settings,
        engine: Engine,
        clock: Clock,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.engine = engine
        self.clock = clock
        self.replay = settings.magma_mode == "replay"
        if transport is None and self.replay:
            from app.magma.replay import ReplayTransport

            transport = ReplayTransport(DEFAULT_FIXTURES)
        self._http = httpx.AsyncClient(
            base_url=settings.magma_base_url, timeout=20.0, transport=transport
        )
        for secret in (settings.magma_secret_key, settings.magma_token, settings.magma_app_id):
            if secret is not None:
                register_secret(secret.get_secret_value())

    async def aclose(self) -> None:
        await self._http.aclose()

    # -- state helpers --
    def _state(self, s: Session) -> AuthState:
        state = s.get(AuthState, 1)
        if state is None:
            state = AuthState(id=1)
            s.add(state)
            s.flush()
        return state

    def _env_token(self) -> str | None:
        return self.settings.magma_token.get_secret_value() if self.settings.magma_token else None

    def token_state(self) -> Literal["active", "invalid", "missing"]:
        return token_state(self.settings, self.engine)

    def _consume_quota(self, state: AuthState, now: datetime) -> None:
        today = now.date().isoformat()
        if state.day_utc != today:
            state.day_utc, state.requests_today = today, 0
        window = as_utc(state.minute_window_start) if state.minute_window_start else None
        if window is None or now - window >= timedelta(seconds=60):
            state.minute_window_start, state.minute_count = now, 0
            window = now
        if state.requests_today >= PER_DAY:
            raise MagmaUnavailable("local_daily_cap")
        if state.minute_count >= PER_MINUTE:
            raise MagmaUnavailable("local_rate_limit", retry_at=window + timedelta(seconds=60))
        state.minute_count += 1
        state.requests_today += 1

    async def _ensure_token(self, s: Session, state: AuthState, now: datetime) -> str:
        env = self._env_token()
        if env:
            env_hash = hashlib.sha256(env.encode()).hexdigest()
            if state.env_token_hash != env_hash:  # a new MAGMA_TOKEN value: adopt it once
                state.env_token_hash, state.token, state.token_invalid = env_hash, env, False
                return env
        if state.token and not state.token_invalid:
            return state.token

        app_id, secret = self.settings.magma_app_id, self.settings.magma_secret_key
        if not (app_id and secret):
            raise MagmaUnavailable("no_credentials")
        last = as_utc(state.last_login_attempt_at) if state.last_login_attempt_at else None
        if last is not None and now - last < LOGIN_GUARD:
            raise MagmaUnavailable("login_guard", retry_at=last + LOGIN_GUARD)

        state.last_login_attempt_at = now
        s.add(state)
        s.commit()  # persist the attempt before the request, so a crash cannot cause a retry storm
        try:
            resp = await self._http.post(
                LOGIN_PATH,
                params={"app_id": app_id.get_secret_value(), "secret_key": secret.get_secret_value()},
            )
        except httpx.HTTPError as exc:
            state.last_error = f"login network error: {type(exc).__name__}"
            raise MagmaUnavailable("network", detail="login") from exc
        if resp.status_code == 200:
            token = resp.json()["token"]
            register_secret(token)
            state.token, state.token_invalid, state.last_error = token, False, None
            log.info("MAGMA login ok")
            return token
        if resp.status_code == 429:
            retry = now + timedelta(seconds=_retry_after(resp))
            state.retry_at = retry
            raise MagmaUnavailable("rate_limited", retry_at=retry, detail="login")
        state.last_error = f"login HTTP {resp.status_code}"
        raise MagmaUnavailable("login_failed", detail=str(resp.status_code))

    # -- public API --
    async def get(self, path: str, params: dict | None = None, *, auth: bool = True) -> MagmaResult:
        now = self.clock.now()
        headers: dict[str, str] = {}
        use_auth = auth and not self.replay

        if use_auth:
            with session(self.engine) as s:
                state = self._state(s)
                try:
                    if state.retry_at and now < as_utc(state.retry_at):
                        raise MagmaUnavailable("retry_after", retry_at=as_utc(state.retry_at))
                    token = await self._ensure_token(s, state, now)
                    self._consume_quota(state, now)
                finally:
                    s.add(state)
                    s.commit()
            headers["Authorization"] = f"Bearer {token}"

        try:
            resp = await self._http.get(path, params=params, headers=headers)
        except httpx.HTTPError as exc:
            raise MagmaUnavailable("network", detail=type(exc).__name__) from exc

        if resp.status_code == 200:
            return self._store(path, params, resp, now)

        if use_auth and resp.status_code in (401, 403, 429):
            with session(self.engine) as s:
                state = self._state(s)
                if resp.status_code == 429:
                    retry = now + timedelta(seconds=_retry_after(resp))
                    state.retry_at = retry
                    s.add(state)
                    s.commit()
                    raise MagmaUnavailable("rate_limited", retry_at=retry)
                state.token_invalid = True
                state.last_error = f"HTTP {resp.status_code} on {path}"
                s.add(state)
                s.commit()
            raise MagmaUnavailable("unauthorized" if resp.status_code == 401 else "forbidden")

        if resp.status_code == 429:
            raise MagmaUnavailable("rate_limited", retry_at=now + timedelta(seconds=_retry_after(resp)))
        raise MagmaUnavailable(f"http_{resp.status_code}")

    def _store(self, path: str, params: dict | None, resp: httpx.Response, now: datetime) -> MagmaResult:
        raw = resp.content
        digest = hashlib.sha256(raw).hexdigest()
        content_type = resp.headers.get("content-type", "")
        payload: Any = resp.json() if "json" in content_type else resp.text
        params_json = json.dumps(params or {}, sort_keys=True)
        with session(self.engine) as s:
            last = s.exec(select(MagmaSnapshot.sha256).where(MagmaSnapshot.endpoint == path,
                                                             MagmaSnapshot.params == params_json)
                          .order_by(MagmaSnapshot.id.desc())).first()
            if last == digest:
                return MagmaResult(payload=payload, raw=raw, fetched_at=now, sha256=digest, status=200)
            s.add(
                MagmaSnapshot(
                    endpoint=path,
                    params=params_json,
                    payload=resp.text,
                    sha256=digest,
                    fetched_at=now,
                )
            )
            s.commit()
        return MagmaResult(payload=payload, raw=raw, fetched_at=now, sha256=digest, status=200)


def token_state(settings: Settings, engine: Engine) -> Literal["active", "invalid", "missing"]:
    if settings.magma_mode == "replay":
        return "active"
    with session(engine) as s:
        state = s.get(AuthState, 1)
    env = settings.magma_token.get_secret_value() if settings.magma_token else None
    if state is None:
        return "active" if env else "missing"
    if env and state.env_token_hash != hashlib.sha256(env.encode()).hexdigest():
        return "active"  # a new env token not tried yet
    if state.token_invalid:
        return "invalid"
    return "active" if state.token else "missing"


def _retry_after(resp: httpx.Response) -> int:
    try:
        return max(1, int(resp.headers.get("Retry-After", "60")))
    except ValueError:
        return 60
