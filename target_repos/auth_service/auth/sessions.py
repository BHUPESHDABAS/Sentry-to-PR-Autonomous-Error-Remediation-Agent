"""Session bookkeeping."""
from datetime import datetime, timezone

IDLE_TIMEOUT_MINUTES = 30


def idle_minutes(session, now=None):
    """Minutes since the session was last active.

    ``last_seen`` is null until the first authenticated request after login;
    such sessions count from ``created_at``.
    """
    now = now or datetime.now(timezone.utc)
    elapsed = now - session["last_seen"]
    return int(elapsed.total_seconds() // 60)


def is_idle(session, now=None):
    return idle_minutes(session, now) >= IDLE_TIMEOUT_MINUTES
