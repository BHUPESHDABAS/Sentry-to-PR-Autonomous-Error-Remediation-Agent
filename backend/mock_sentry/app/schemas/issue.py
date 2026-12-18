from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class IssueUpdate(BaseModel):
    status: Literal["resolved", "unresolved", "ignored", "resolvedInNextRelease"]
    # Free-form, e.g. {"pendingPR": "https://github.com/..."} for "resolved (pending PR)".
    statusDetails: dict[str, Any] = Field(default_factory=dict)
