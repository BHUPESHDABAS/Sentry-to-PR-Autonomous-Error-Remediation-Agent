"""Run bookkeeping (spec section 10). LangGraph checkpoint tables are separate."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agent.core.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    issues_seen: Mapped[int] = mapped_column(Integer, default=0)
    prs_opened: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)

    issue_runs: Mapped[list["IssueRun"]] = relationship(back_populates="run")


class IssueRun(Base):
    __tablename__ = "issue_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    issue_id: Mapped[str] = mapped_column(String(64), index=True)
    project: Mapped[str] = mapped_column(String(100), default="")
    title: Mapped[str] = mapped_column(Text, default="")
    # skipped | fixed | failed | needs_human | deferred | running
    status: Mapped[str] = mapped_column(String(20), default="running")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    pr_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    run: Mapped[Run] = relationship(back_populates="issue_runs")
    attempt_rows: Mapped[list["Attempt"]] = relationship(back_populates="issue_run")


class Attempt(Base):
    __tablename__ = "attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_run_id: Mapped[int] = mapped_column(ForeignKey("issue_runs.id"), index=True)
    attempt_no: Mapped[int] = mapped_column(Integer)
    patch: Mapped[str] = mapped_column(Text, default="")
    new_test_result: Mapped[str] = mapped_column(String(10), default="")
    suite_result: Mapped[str] = mapped_column(String(10), default="")
    log_excerpt: Mapped[str] = mapped_column(Text, default="")
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)

    issue_run: Mapped[IssueRun] = relationship(back_populates="attempt_rows")
