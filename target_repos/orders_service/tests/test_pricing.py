from orders.pricing import apply_discount, bulk_discount_pct, subtotal, with_tax


def test_subtotal():
    assert subtotal([{"price": 2.5, "qty": 2}, {"price": 1.0, "qty": 3}]) == 8.0


def test_with_tax():
    assert with_tax(100) == 108.0


def test_apply_discount():
    assert apply_discount(100.0, 4, 10) == 22.5


def test_apply_discount_no_discount():
    assert apply_discount(30.0, 3, 0) == 10.0


def test_bulk_discount_pct():
    assert bulk_discount_pct(1) == 0
    assert bulk_discount_pct(10) == 5
    assert bulk_discount_pct(50) == 10
