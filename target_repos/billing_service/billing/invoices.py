"""Invoice calculations."""


def line_total(line):
    return round(line["unit_price"] * line["qty"], 2)


def invoice_summary(lines):
    """Return subtotal, tax and grand total for invoice lines.

    Each line has ``unit_price`` and ``qty``; tax-exempt lines are sent by the
    catalogue service without a ``tax`` field.
    """
    subtotal = 0.0
    tax = 0.0
    for line in lines:
        amount = line_total(line)
        subtotal += amount
        tax += amount * line["tax"]
    return {
        "subtotal": round(subtotal, 2),
        "tax": round(tax, 2),
        "total": round(subtotal + tax, 2),
    }


def split_installments(total, n):
    """Split ``total`` into ``n`` installments; the last one absorbs rounding."""
    base = round(total / n, 2)
    parts = [base] * n
    remainder = round(total - base * n, 2)
    parts[n] = round(parts[n] + remainder, 2)
    return parts
