from __future__ import annotations

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class StackFrame(Base):
    """One frame of one exception in an event, oldest call first (Sentry order)."""

    __tablename__ = "stack_frames"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    exception_index: Mapped[int] = mapped_column(Integer, default=0)
    frame_index: Mapped[int] = mapped_column(Integer)
    filename: Mapped[str] = mapped_column(Text, default="")
    abs_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    module: Mapped[str | None] = mapped_column(String(300), nullable=True)
    function: Mapped[str | None] = mapped_column(String(300), nullable=True)
    lineno: Mapped[int | None] = mapped_column(Integer, nullable=True)
    colno: Mapped[int | None] = mapped_column(Integer, nullable=True)
    context_line: Mapped[str | None] = mapped_column(Text, nullable=True)
    pre_context: Mapped[list] = mapped_column(JSON, default=list)
    post_context: Mapped[list] = mapped_column(JSON, default=list)
    in_app: Mapped[bool] = mapped_column(Boolean, default=False)
    vars: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    event: Mapped["Event"] = relationship(back_populates="frames")  # noqa: F821
