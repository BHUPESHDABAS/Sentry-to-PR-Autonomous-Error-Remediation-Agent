from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models._types import UTCDateTime, utcnow


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("issues.id"), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    title: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text, default="")
    level: Mapped[str] = mapped_column(String(20), default="error")
    platform: Mapped[str] = mapped_column(String(50), default="python")
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    received: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    release: Mapped[str | None] = mapped_column(String(100), nullable=True)
    environment: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tags: Mapped[dict] = mapped_column(JSON, default=dict)
    # Exception chain without frames ({type, value, module, mechanism});
    # frames live in stack_frames.
    exceptions: Mapped[list] = mapped_column(JSON, default=list)
    contexts: Mapped[dict] = mapped_column(JSON, default=dict)
    extra: Mapped[dict] = mapped_column(JSON, default=dict)

    issue: Mapped["Issue"] = relationship(back_populates="events")  # noqa: F821
    frames: Mapped[list["StackFrame"]] = relationship(  # noqa: F821
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="(StackFrame.exception_index, StackFrame.frame_index)",
    )
