"""Role based access control."""

ROLE_PERMISSIONS = {
    "admin": {"users:read", "users:write", "billing:read", "billing:write"},
    "support": {"users:read", "billing:read"},
    "member": {"users:read"},
}


def has_permission(user, permission):
    """True if ``user`` may perform ``permission``.

    Users with a role that is not configured here get no permissions.
    """
    return permission in ROLE_PERMISSIONS[user["role"]]


def permissions_for(roles):
    perms = set()
    for role in roles:
        perms |= ROLE_PERMISSIONS.get(role, set())
    return perms
