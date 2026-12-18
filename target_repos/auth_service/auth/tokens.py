"""Access token helpers."""
from datetime import datetime, timezone


def parse_expiry(token):
    """Return the token's expiry as an aware UTC datetime.

    ``token["exp"]`` is an ISO 8601 timestamp written by the issuer; newer
    issuers include microseconds (``2026-12-19T09:12:00.123456``).
    """
    exp = datetime.strptime(token["exp"], "%Y-%m-%dT%H:%M:%S")
    return exp.replace(tzinfo=timezone.utc)


def is_expired(token, now=None):
    now = now or datetime.now(timezone.utc)
    return parse_expiry(token) <= now
