from auth.rate_limit import MAX_LOCKOUT_SECONDS, lockout_seconds


def test_first_failures_are_free():
    assert lockout_seconds(0) == 0
    assert lockout_seconds(1) == 0


def test_backoff_grows():
    assert lockout_seconds(2) == 5
    assert lockout_seconds(4) == 120


def test_many_failures_hit_max():
    assert lockout_seconds(10) == MAX_LOCKOUT_SECONDS
