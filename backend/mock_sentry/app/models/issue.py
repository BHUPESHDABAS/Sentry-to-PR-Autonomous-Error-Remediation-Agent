from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models._types import UTCDateTime, utcnow


class Issue(Base):
    """A group of events sharing a fingerprint (Sentry calls this a group)."""

    __tablename__ = "issues"
    __table_args__ = (UniqueConstraint("project_id", "fingerprint"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    short_id: Mapped[str] = mapped_column(String(120))
    fingerprint: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(Text)
    culprit: Mapped[str] = mapped_column(Text, default="")
    level: Mapped[str] = mapped_column(String(20), default="error")
    status: Mapped[str] = mapped_column(String(20), default="unresolved", index=True)
    status_details: Mapped[dict] = mapped_column(JSON, default=dict)
    exc_type: Mapped[str] = mapped_column(String(200), default="")
    exc_value: Mapped[str] = mapped_column(Text, default="")
    filename: Mapped[str] = mapped_column(Text, default="")
    function: Mapped[str] = mapped_column(String(200), default="")
    times_seen: Mapped[int] = mapped_column(Integer, default=0)
    first_seen: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    last_seen: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)

    project: Mapped["Project"] = relationship(back_populates="issues")  # noqa: F821
    events: Mapped[list["Event"]] = relationship(  # noqa: F821
        back_populates="issue", cascade="all, delete-orphan"
    )
