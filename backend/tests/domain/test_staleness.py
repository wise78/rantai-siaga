from datetime import UTC, datetime, timedelta

from app.domain.staleness import is_stale

F = datetime(2026, 12, 11, 7, 0, tzinfo=UTC)


def test_stale_status_after_30_min():
    assert is_stale("status", F, F + timedelta(minutes=29)) is False
    assert is_stale("status", F, F + timedelta(minutes=31)) is True


def test_var_level3_7h_level1_26h():
    assert is_stale("var", F, F + timedelta(hours=6, minutes=59), level=3) is False
    assert is_stale("var", F, F + timedelta(hours=7, minutes=1), level=4) is True
    assert is_stale("var", F, F + timedelta(hours=25), level=1) is False
    assert is_stale("var", F, F + timedelta(hours=26, minutes=1), level=2) is True


def test_event_24h():
    assert is_stale("event", F, F + timedelta(hours=23)) is False
    assert is_stale("event", F, F + timedelta(hours=24, minutes=1)) is True


def test_naive_fetched_at_is_treated_as_utc():
    assert is_stale("status", F.replace(tzinfo=None), F + timedelta(minutes=10)) is False
