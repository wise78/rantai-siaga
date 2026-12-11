"""FastAPI application factory. Run with `rantai-api` (uvicorn, one worker)."""

import logging
import secrets
from dataclasses import dataclass, field
from datetime import datetime

from fastapi import FastAPI, Request
from sqlalchemy.engine import Engine

from app.api import (
    routes_auth,
    routes_bpbd,
    routes_gladi,
    routes_petugas,
    routes_public,
    routes_sms,
    routes_stream,
)
from app.api.security import RateLimiter
from app.channels.ntfy import NtfyPublisher
from app.clock import Clock, SystemClock
from app.config import Settings, get_settings
from app.db import init_db
from app.domain.cards import CardLibrary
from app.domain.geo import DesaIndex
from app.domain.pipeline import Pipeline
from app.paths import CARDS, DESA_FILES

log = logging.getLogger(__name__)
VOLCANO_KRB_NAMES = {"MER": "MERAPI", "SLA": "SLAMET"}  # MAGMA volcano code -> KRB layer name (namobj)


@dataclass
class ApiContext:
    settings: Settings
    engine: Engine
    clock: Clock
    cards: CardLibrary
    jwt_secret: str
    limiter: RateLimiter
    stream_max_seconds: float | None
    pipeline: Pipeline
    ntfy: NtfyPublisher | None = None
    # failed logins per (username, client IP): a guesser locks only itself out of shared accounts (juri)
    lockouts: dict[tuple[str, str], tuple[int, datetime | None]] = field(default_factory=dict)


def create_app(settings: Settings | None = None, engine: Engine | None = None, clock: Clock | None = None,
               cards: CardLibrary | None = None, stream_max_seconds: float | None = None,
               index: DesaIndex | None = None) -> FastAPI:
    settings = settings or get_settings()
    if settings.jwt_secret is not None:
        jwt_secret = settings.jwt_secret.get_secret_value()
    elif settings.magma_mode == "replay":
        jwt_secret = secrets.token_urlsafe(32)
        log.warning("JWT_SECRET not set: using an ephemeral secret (development only)")
    else:
        raise RuntimeError("JWT_SECRET must be set in .env for live mode")
    app = FastAPI(title="Rantai Siaga API", docs_url=None, redoc_url=None, openapi_url=None)
    cards = cards or CardLibrary.load(CARDS)
    index = index or DesaIndex.load(DESA_FILES)
    pipeline = Pipeline(index=index, cards=cards, names=VOLCANO_KRB_NAMES, delivery_mode=settings.delivery_mode)
    app.state.ctx = ApiContext(
        settings=settings, engine=engine or init_db(settings.db_path), clock=clock or SystemClock(),
        cards=cards, jwt_secret=jwt_secret, limiter=RateLimiter(), stream_max_seconds=stream_max_seconds,
        pipeline=pipeline, ntfy=NtfyPublisher.from_settings(settings),
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    for module in (routes_public, routes_auth, routes_bpbd, routes_petugas, routes_sms, routes_stream, routes_gladi):
        app.include_router(module.router)
    app.include_router(routes_bpbd.admin_router)
    return app


def serve() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    uvicorn.run("app.api.main:create_app", factory=True, host="127.0.0.1", port=8000, workers=1,
                proxy_headers=True, forwarded_allow_ips="127.0.0.1")
