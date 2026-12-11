"""Authentication and request-hardening helpers (spec §9)."""

import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, HTTPException, Request
from sqlmodel import Session, select

from app.models import AdminUser, Contact

_hasher = PasswordHasher()  # argon2id
SESSION_COOKIE = "rs_session"
SESSION_TTL = timedelta(hours=8)
LOCKOUT_AFTER = 5
LOCKOUT_FOR = timedelta(minutes=15)
ACCOUNT_LOCK_AFTER = 30  # failures from all clients together; per-client lock stays at LOCKOUT_AFTER


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerificationError:
        return False


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(24)


def make_session(secret: str, user: AdminUser, now: datetime) -> str:
    return jwt.encode({"sub": user.username, "role": user.role, "exp": now + SESSION_TTL}, secret, algorithm="HS256")


def read_session(secret: str, token: str) -> dict | None:
    try:
        return jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


class RateLimiter:
    """Small in-memory sliding-window limiter (one per app instance)."""

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def allow(self, scope: str, key: str, per_minute: int) -> bool:
        now = time.monotonic()
        window = self._hits[(scope, key)]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= per_minute:
            return False
        window.append(now)
        return True


def rate_limit(scope: str, per_minute: int):
    def dependency(request: Request) -> None:
        limiter: RateLimiter = request.app.state.ctx.limiter
        key = request.client.host if request.client else "unknown"
        if not limiter.allow(scope, key, per_minute):
            raise HTTPException(429, "Terlalu banyak permintaan, coba lagi sebentar lagi")

    return dependency


def csrf_guard(request: Request) -> None:
    """State-changing requests must carry our custom header and, if present, a same-origin Origin."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if request.headers.get("x-requested-with") != "rantai":
        raise HTTPException(403, "CSRF check failed")
    origin = request.headers.get("origin")
    if origin:
        allowed = {f"{request.url.scheme}://{request.url.netloc}"}
        public = urlsplit(request.app.state.ctx.settings.public_base_url)
        allowed.add(f"{public.scheme}://{public.netloc}")
        if origin.rstrip("/") not in allowed:
            raise HTTPException(403, "CSRF origin check failed")


def get_db(request: Request):
    with Session(request.app.state.ctx.engine, expire_on_commit=False) as session:
        yield session


def current_user(request: Request, db: Session = Depends(get_db)) -> AdminUser:
    token = request.cookies.get(SESSION_COOKIE)
    claims = read_session(request.app.state.ctx.jwt_secret, token) if token else None
    if not claims:
        raise HTTPException(401, "Silakan masuk")
    user = db.exec(select(AdminUser).where(AdminUser.username == claims["sub"])).first()
    if user is None:
        raise HTTPException(401, "Silakan masuk")
    return user


def require_drill_access(db, user, drill_run_id: int) -> None:
    """Demo (judge) accounts see only the drills they started; real data (0) and other roles are unaffected."""
    from app.models import DrillRun

    if user.role != "demo" or not drill_run_id or drill_run_id <= 0:
        return
    run = db.get(DrillRun, drill_run_id)
    if run is None or run.started_by != user.id:
        raise HTTPException(403, "Gladi ini milik sesi lain")


def require_roles(*roles: str):
    def dependency(user: AdminUser = Depends(current_user)) -> AdminUser:
        if user.role not in roles:
            raise HTTPException(403, "Tidak diizinkan")
        return user

    return dependency


def current_petugas(request: Request, db: Session = Depends(get_db)) -> Contact:
    raw = request.headers.get("x-petugas-token", "")
    if not raw or len(raw) > 200:
        raise HTTPException(401, "Tautan petugas tidak valid")
    contact = db.exec(select(Contact).where(Contact.access_token_hash == hash_token(raw))).first()
    if contact is None or not contact.active:
        raise HTTPException(401, "Tautan petugas tidak valid atau sudah dicabut")
    return contact


def utcnow() -> datetime:
    return datetime.now(UTC)


def mask_phone(phone: str) -> str:
    """Judges' demo role never sees full phone numbers."""
    return phone if len(phone) < 8 else f"{phone[:6]}****{phone[-4:]}"


def petugas_token(secret: str, contact_id: int) -> str:
    """Staff link token for SYNTHETIC demo contacts, derived from the server secret (nothing stored raw).

    Real contacts get random tokens (new_token) shown once at creation.
    """
    import base64
    import hmac

    digest = hmac.new(secret.encode(), f"petugas:{contact_id}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest[:24]).decode().rstrip("=")
