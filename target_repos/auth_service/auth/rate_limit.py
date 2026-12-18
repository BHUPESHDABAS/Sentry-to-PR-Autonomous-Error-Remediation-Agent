"""Login throttling."""

# Lockout in seconds after the Nth consecutive failure (index = failures).
BACKOFF_SECONDS = [0, 0, 5, 30, 120]
MAX_LOCKOUT_SECONDS = 900


def lockout_seconds(failed_attempts):
    """Seconds a user must wait after ``failed_attempts`` consecutive failures."""
    if failed_attempts > len(BACKOFF_SECONDS):
        return MAX_LOCKOUT_SECONDS
    return BACKOFF_SECONDS[failed_attempts]
