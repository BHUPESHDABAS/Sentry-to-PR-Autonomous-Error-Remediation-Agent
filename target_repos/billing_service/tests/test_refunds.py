import pytest

from billing.refunds import RefundError, refund_amount


def test_refund_full_amount():
    assert refund_amount({"captured": 50.0}, 50.0) == 50.0


def test_refund_rejects_non_positive():
    with pytest.raises(RefundError):
        refund_amount({"captured": 50.0}, 0)

