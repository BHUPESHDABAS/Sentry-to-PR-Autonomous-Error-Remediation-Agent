from billing.currency import convert


def test_convert_usd():
    assert convert(10.0, "USD") == 10.0


def test_convert_eur():
    assert convert(100.0, "EUR") == 92.0


def test_convert_jpy_has_no_decimals():
    assert convert(1.0, "JPY") == 151.0
