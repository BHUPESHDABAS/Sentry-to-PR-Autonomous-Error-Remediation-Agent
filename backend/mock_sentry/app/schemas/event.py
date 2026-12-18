"""Ingest payload: the shape Sentry SDKs send (snake_case frame fields)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Level = Literal["fatal", "error", "warning", "info", "debug"]


class FrameIn(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    filename: str = ""
    abs_path: str | None = None
    module: str | None = None
    function: str | None = None
    lineno: int | None = Field(default=None, ge=0)
    colno: int | None = None
    context_line: str | None = None
    pre_context: list[str] = Field(default_factory=list)
    post_context: list[str] = Field(default_factory=list)
    in_app: bool = True
    vars: dict[str, Any] | None = None


class StacktraceIn(BaseModel):
    frames: list[FrameIn] = Field(default_factory=list)


class ExceptionValueIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: str = Field(min_length=1)
    value: str = ""
    module: str | None = None
    stacktrace: StacktraceIn = Field(default_factory=StacktraceIn)
    mechanism: dict[str, Any] | None = None


class ExceptionIn(BaseModel):
    values: list[ExceptionValueIn] = Field(min_length=1)


class EventIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    # "id" is the spec's name, "event_id" the SDK's; either may be sent.
    id: str | None = None
    event_id: str | None = None
    title: str | None = None
    message: str | None = None
    level: Level = "error"
    platform: str = "python"
    timestamp: datetime | None = None
    release: str | None = None
    environment: str | None = None
    exception: ExceptionIn
    tags: dict[str, str] = Field(default_factory=dict)
    contexts: dict[str, Any] = Field(default_factory=dict)
    extra: dict[str, Any] = Field(default_factory=dict)

    @field_validator("tags", mode="before")
    @classmethod
    def _tags_from_pairs(cls, value: Any) -> Any:
        # SDKs may send tags as [[key, value], ...] or [{"key", "value"}, ...].
        if isinstance(value, list):
            out = {}
            for item in value:
                if isinstance(item, dict):
                    out[str(item["key"])] = str(item["value"])
                else:
                    key, val = item
                    out[str(key)] = str(val)
            return out
        if isinstance(value, dict):
            return {str(k): str(v) for k, v in value.items()}
        return value
