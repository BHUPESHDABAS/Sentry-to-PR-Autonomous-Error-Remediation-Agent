from datetime import datetime, timedelta, timezone

from auth.sessions import idle_minutes, is_idle

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)


def test_idle_minutes():
    session = {"created_at": NOW - timedelta(hours=2), "last_seen": NOW - timedelta(minutes=12)}
    assert idle_minutes(session, NOW) == 12


def test_is_idle():
    session = {"created_at": NOW - timedelta(hours=2), "last_seen": NOW - timedelta(minutes=45)}
    assert is_idle(session, NOW)
