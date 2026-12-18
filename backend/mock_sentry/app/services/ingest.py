"""Store an incoming event and group it into an issue."""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Event, Issue, Project, StackFrame
from app.schemas.event import EventIn
from app.services import grouping

_EVENT_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def get_or_create_project(db: Session, org_slug: str, project_slug: str) -> Project:
    project = db.scalar(
        select(Project).where(Project.org_slug == org_slug, Project.slug == project_slug)
    )
    if project is None:
        project = Project(org_slug=org_slug, slug=project_slug, name=project_slug)
        db.add(project)
        db.flush()
    return project


def _event_id(payload: EventIn) -> str:
    candidate = (payload.event_id or payload.id or "").replace("-", "").lower()
    return candidate if _EVENT_ID_RE.match(candidate) else uuid.uuid4().hex


def ingest_event(db: Session, org_slug: str, project_slug: str, payload: EventIn) -> Event:
    project = get_or_create_project(db, org_slug, project_slug)
    ts = payload.timestamp or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)

    exc = grouping.primary_exception(payload)
    frame = grouping.culprit_frame(exc)
    fp = grouping.fingerprint(payload)

    issue = db.scalar(select(Issue).where(Issue.project_id == project.id, Issue.fingerprint == fp))
    if issue is None:
        seq = len(project.issues) + 1
        issue = Issue(
            project_id=project.id,
            short_id=f"{project.slug.upper()}-{seq}",
            fingerprint=fp,
            title=grouping.title(payload),
            culprit=grouping.culprit(payload),
            level=payload.level,
            exc_type=exc.type,
            exc_value=exc.value,
            filename=frame.filename if frame else "",
            function=(frame.function or "") if frame else "",
            first_seen=ts,
            last_seen=ts,
            times_seen=0,
        )
        db.add(issue)
        db.flush()
    elif issue.status == "resolved":
        # A new event on a resolved issue is a regression: reopen it.
        issue.status = "unresolved"
        issue.status_details = {"regression": True}

    issue.times_seen += 1
    issue.first_seen = min(issue.first_seen, ts)
    issue.last_seen = max(issue.last_seen, ts)

    tags = dict(payload.tags)
    if payload.environment:
        tags.setdefault("environment", payload.environment)
    if payload.release:
        tags.setdefault("release", payload.release)
    tags.setdefault("level", payload.level)

    event = Event(
        event_id=_event_id(payload),
        issue_id=issue.id,
        project_id=project.id,
        title=grouping.title(payload),
        message=payload.message or "",
        level=payload.level,
        platform=payload.platform,
        timestamp=ts,
        release=tags.get("release"),
        environment=tags.get("environment"),
        tags=tags,
        exceptions=[
            {"type": v.type, "value": v.value, "module": v.module, "mechanism": v.mechanism}
            for v in payload.exception.values
        ],
        contexts=payload.contexts,
        extra=payload.extra,
    )
    for exc_index, value in enumerate(payload.exception.values):
        for frame_index, f in enumerate(value.stacktrace.frames):
            event.frames.append(
                StackFrame(
                    exception_index=exc_index,
                    frame_index=frame_index,
                    filename=f.filename,
                    abs_path=f.abs_path,
                    module=f.module,
                    function=f.function,
                    lineno=f.lineno,
                    colno=f.colno,
                    context_line=f.context_line,
                    pre_context=f.pre_context,
                    post_context=f.post_context,
                    in_app=f.in_app,
                    vars=f.vars,
                )
            )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event
