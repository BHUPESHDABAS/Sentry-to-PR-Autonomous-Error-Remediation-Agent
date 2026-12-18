from billing.invoices import invoice_summary, line_total


def test_line_total():
    assert line_total({"unit_price": 9.99, "qty": 3}) == 29.97


def test_invoice_summary():
    lines = [{"unit_price": 10.0, "qty": 2, "tax": 0.1}, {"unit_price": 5.0, "qty": 1, "tax": 0.2}]
    assert invoice_summary(lines) == {"subtotal": 25.0, "tax": 3.0, "total": 28.0}

