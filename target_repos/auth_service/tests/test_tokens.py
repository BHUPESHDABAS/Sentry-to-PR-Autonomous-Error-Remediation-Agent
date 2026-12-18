from datetime import datetime, timezone

from auth.tokens import is_expired, parse_expiry


def test_parse_expiry():
    assert parse_expiry({"exp": "2026-12-19T09:12:00"}) == datetime(2026, 12, 19, 9, 12, tzinfo=timezone.utc)


def test_is_expired():
    now = datetime(2026, 12, 20, tzinfo=timezone.utc)
    assert is_expired({"exp": "2026-12-19T09:12:00"}, now)
    assert not is_expired({"exp": "2027-01-01T00:00:00"}, now)
