"""Shared request dependencies."""
from __future__ import annotations

import hmac

from fastapi import Header, HTTPException, status

from app.core.config import get_settings


def require_token(authorization: str | None = Header(default=None)) -> None:
    """Sentry API auth: ``Authorization: Bearer <token>``.

    Enforced only when SENTRY_AUTH_TOKEN is set, so the local demo works
    without credentials.
    """
    expected = get_settings().auth_token
    if not expected:
        return
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(token, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
