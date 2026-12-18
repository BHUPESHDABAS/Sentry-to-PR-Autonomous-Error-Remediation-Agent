"""Shipping estimates and labels."""
from datetime import datetime, timedelta

TRANSIT_DAYS = {"standard": 5, "express": 2, "overnight": 1}


def estimate_delivery(order_date, method="standard"):
    """Return the estimated delivery date (``YYYY-MM-DD``) for an order.

    ``order_date`` is the order's ``created_at`` timestamp as stored by the
    API (ISO 8601).
    """
    placed = datetime.strptime(order_date, "%Y-%m-%d")
    eta = placed + timedelta(days=TRANSIT_DAYS[method])
    return eta.strftime("%Y-%m-%d")


def format_label(address):
    """Render a shipping label from an address dict."""
    lines = [
        address["name"].strip(),
        address["line1"].strip(),
        address.get("line2").strip(),
        f'{address["city"].strip()}, {address["postcode"].strip()}',
        address["country"].strip().upper(),
    ]
    return "\n".join(line for line in lines if line)
