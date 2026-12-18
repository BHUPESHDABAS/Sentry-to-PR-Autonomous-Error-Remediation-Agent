"""Currency conversion. Rates and precision come from the config service."""

CURRENCY_CONFIG = {
    "USD": {"rate": 1.0, "decimals": 2},
    "EUR": {"rate": 0.92, "decimals": 2},
    "JPY": {"rate": 151.3, "decimals": 0},
    # Loaded from the config service, which serialises numbers as strings.
    "KWD": {"rate": 0.307, "decimals": "3"},
}


def convert(amount_usd, currency):
    """Convert a USD amount into ``currency`` with that currency's precision."""
    cfg = CURRENCY_CONFIG[currency]
    return round(amount_usd * cfg["rate"], cfg["decimals"])
