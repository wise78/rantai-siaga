"""Database tables (spec §7). Times are stored in UTC."""

from datetime import datetime

from sqlmodel import Field, SQLModel


class AuthState(SQLModel, table=True):
    """Single row (id=1): MAGMA token, login guard and local rate-limit counters."""

    id: int = Field(default=1, primary_key=True)
    token: str | None = None
    token_invalid: bool = False
    last_login_attempt_at: datetime | None = None
    retry_at: datetime | None = None
    day_utc: str | None = None
    requests_today: int = 0
    minute_window_start: datetime | None = None
    minute_count: int = 0
    last_error: str | None = None


class MagmaSnapshot(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    endpoint: str = Field(index=True)
    params: str = "{}"
    payload: str
    sha256: str = Field(index=True)
    fetched_at: datetime
    source_published_at: datetime | None = None


class PollJob(SQLModel, table=True):
    name: str = Field(primary_key=True)
    interval_s: int
    next_run_at: datetime | None = None
    last_ok_at: datetime | None = None
    last_error: str | None = None
    consecutive_failures: int = 0
