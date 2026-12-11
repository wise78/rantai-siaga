from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.api.security import (
    ACCOUNT_LOCK_AFTER,
    LOCKOUT_AFTER,
    LOCKOUT_FOR,
    SESSION_COOKIE,
    SESSION_TTL,
    csrf_guard,
    current_user,
    get_db,
    make_session,
    rate_limit,
    verify_password,
)
from app.clock import as_utc
from app.models import AdminUser, AuditLog

router = APIRouter(prefix="/api/auth", dependencies=[Depends(csrf_guard)])


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


@router.post("/login", dependencies=[Depends(rate_limit("login", 10))])
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    ctx = request.app.state.ctx
    now = ctx.clock.now()
    user = db.exec(select(AdminUser).where(AdminUser.username == body.username)).first()
    key = (body.username, request.client.host if request.client else "unknown")
    failures, locked_until = ctx.lockouts.get(key, (0, None))
    account_locked = user is not None and user.locked_until and as_utc(user.locked_until) > now
    if account_locked or (locked_until and as_utc(locked_until) > now):
        raise HTTPException(423, "Akun dikunci sementara karena terlalu banyak percobaan gagal")
    if user is None or not verify_password(user.password_hash, body.password):
        if user is not None:
            failures += 1
            ctx.lockouts[key] = (0, now + LOCKOUT_FOR) if failures >= LOCKOUT_AFTER else (failures, None)
            user.failed_attempts += 1  # account-wide count: many IPs together still hit a lock
            if user.failed_attempts >= ACCOUNT_LOCK_AFTER:
                user.locked_until, user.failed_attempts = now + LOCKOUT_FOR, 0
            db.add(user)
            db.add(AuditLog(at=now, actor=body.username, action="login_failed"))
            db.commit()
        raise HTTPException(401, "Nama pengguna atau kata sandi salah")
    ctx.lockouts.pop(key, None)
    user.failed_attempts, user.locked_until = 0, None
    db.add(user)
    db.add(AuditLog(at=now, actor=user.username, action="login"))
    db.commit()
    secure = request.url.scheme == "https"
    response.set_cookie(SESSION_COOKIE, make_session(ctx.jwt_secret, user, now), httponly=True, secure=secure,
                        samesite="strict", max_age=int(SESSION_TTL.total_seconds()), path="/")
    return {"username": user.username, "role": user.role}


@router.post("/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: AdminUser = Depends(current_user)) -> dict:
    return {"username": user.username, "role": user.role}
