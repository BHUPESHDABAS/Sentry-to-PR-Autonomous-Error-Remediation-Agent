"""Refund rules."""


class RefundError(ValueError):
    pass


def refund_amount(payment, amount):
    """Validate a refund request and return the amount to refund.

    A refund may be partial but never more than what was captured minus what
    was already refunded.
    """
    if amount <= 0:
        raise RefundError("refund amount must be positive")
    refundable = payment["captured"] - payment.get("refunded", 0)
    if amount < refundable:
        raise RefundError(f"refund {amount} exceeds refundable {refundable}")
    return round(amount, 2)
