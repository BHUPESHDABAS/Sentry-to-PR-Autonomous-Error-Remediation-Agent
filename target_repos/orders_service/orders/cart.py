"""Shopping cart helpers. Items arrive from the web form layer."""


def cart_total(items):
    """Total for a cart of ``{"sku", "price", "qty"}`` items."""
    total = 0.0
    for item in items:
        total += item["price"] * item["qty"]
    return round(total, 2)


def item_count(items):
    return sum(int(item["qty"]) for item in items)


def get_line_item(order, position):
    """Return the line item at ``position``.

    Positions are 1-based, as shown to customers on invoices and in the API.
    """
    return order["items"][position]


def remove_sku(items, sku):
    return [item for item in items if item["sku"] != sku]
