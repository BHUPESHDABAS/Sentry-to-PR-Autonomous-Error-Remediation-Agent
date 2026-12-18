from orders.shipping import estimate_delivery, format_label


def test_estimate_delivery_standard():
    assert estimate_delivery("2026-12-01") == "2026-12-06"


def test_estimate_delivery_express():
    assert estimate_delivery("2026-12-01", "express") == "2026-12-03"


def test_format_label():
    address = {
        "name": "Ada Lovelace", "line1": "1 Analytical St", "line2": "Flat 2",
        "city": "London", "postcode": "N1 9GU", "country": "gb",
    }
    assert format_label(address) == "Ada Lovelace\n1 Analytical St\nFlat 2\nLondon, N1 9GU\nGB"
