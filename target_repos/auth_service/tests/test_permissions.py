from auth.permissions import has_permission, permissions_for


def test_admin_can_write_billing():
    assert has_permission({"role": "admin"}, "billing:write")


def test_member_cannot_write_users():
    assert not has_permission({"role": "member"}, "users:write")


def test_permissions_for():
    assert permissions_for(["member", "support"]) == {"users:read", "billing:read"}
