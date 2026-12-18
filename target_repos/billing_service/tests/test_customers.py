from billing.customers import billing_email, display_name


def test_billing_email_uses_contact():
    customer = {"email": "owner@acme.test", "contact": {"email": " Billing@Acme.test "}}
    assert billing_email(customer) == "billing@acme.test"


def test_display_name():
    assert display_name({"name": "Ada", "company": None}) == "Ada"
    assert display_name({"name": "Ada", "company": "Acme"}) == "Acme"
