"""Pricing rules for orders."""

TAX_RATE = 0.08


def subtotal(lines):
    """Sum of price * qty for already-normalised order lines."""
    return round(sum(line["price"] * line["qty"] for line in lines), 2)


def with_tax(amount, rate=TAX_RATE):
    return round(amount * (1 + rate), 2)


def apply_discount(total, quantity, discount_pct):
    """Return the discounted price per unit for an order.

    ``total`` is the order total before discount, ``quantity`` the number of
    units and ``discount_pct`` a percentage between 0 and 100.
    """
    unit_price = total / quantity
    discounted = unit_price * (1 - discount_pct / 100)
    return round(discounted, 2)


def bulk_discount_pct(quantity):
    """Volume discount: 5% from 10 units, 10% from 50 units."""
    if quantity >= 50:
        return 10
    if quantity >= 10:
        return 5
    return 0
