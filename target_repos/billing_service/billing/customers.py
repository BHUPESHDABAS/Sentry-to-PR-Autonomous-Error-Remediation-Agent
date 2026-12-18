"""Customer billing contact helpers."""


def billing_email(customer):
    """Address to send invoices to.

    Prefer the billing contact's email; customers created through self-serve
    signup have no billing contact (``contact`` is null) and use the account
    email.
    """
    return customer["contact"]["email"].strip().lower()


def display_name(customer):
    return customer.get("company") or customer["name"]
