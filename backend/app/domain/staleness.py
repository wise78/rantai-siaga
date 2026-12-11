"""Rule 8.4: cached data must not be presented as current once it is too old (spec §8 item 4)."""

from datetime import datetime, timedelta
from typing import Literal

from app.clock import as_utc

STATUS_MAX_AGE = timedelta(minutes=30)
VAR_MAX_AGE_HIGH = timedelta(hours=7)  # Level III/IV: 6-hour reporting cadence
VAR_MAX_AGE_LOW = timedelta(hours=26)  # Level I/II: 24-hour cadence
EVENT_MAX_AGE = timedelta(hours=24)


def is_stale(
    kind: Literal["status", "var", "event"],
    fetched_at: datetime,
    now: datetime,
    level: int | None = None,
) -> bool:
    if kind == "status":
        max_age = STATUS_MAX_AGE
    elif kind == "var":
        max_age = VAR_MAX_AGE_HIGH if (level or 0) >= 3 else VAR_MAX_AGE_LOW
    else:
        max_age = EVENT_MAX_AGE
    return now - as_utc(fetched_at) > max_age
