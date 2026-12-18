from orders.cart import cart_total, item_count, remove_sku

ITEMS = [{"sku": "A", "price": 2.0, "qty": 3}, {"sku": "B", "price": 1.5, "qty": 2}]


def test_cart_total():
    assert cart_total(ITEMS) == 9.0


def test_item_count():
    assert item_count(ITEMS) == 5


def test_remove_sku():
    assert remove_sku(ITEMS, "A") == [ITEMS[1]]
