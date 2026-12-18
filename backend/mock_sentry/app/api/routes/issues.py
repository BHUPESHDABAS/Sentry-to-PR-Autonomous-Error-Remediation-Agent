"""Sentry issue endpoints (minimal subset of the public API)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_token
from app.api.pagination import parse_cursor, set_link_header
from app.core.config import get_settings
from app.core.database import get_db
from app.models import Event, Issue, Project
from app.schemas.issue import IssueUpdate
from app.services.serializers import event_summary_to_api, event_to_api, issue_to_api

router = APIRouter(prefix="/api/0", tags=["issues"], dependencies=[Depends(require_token)])

_PERIOD_RE = re.compile(r"^(\d+)([smhdw])$")
_PERIOD_UNITS = {"s": "seconds", "m": "minutes", "h": "hours", "d": "days", "w": "weeks"}
_SORTS = {
    "date": Issue.last_seen.desc(),
    "new": Issue.first_seen.desc(),
    "freq": Issue.times_seen.desc(),
}


def parse_stats_period(value: str | None) -> timedelta | None:
    if not value:
        return None
    match = _PERIOD_RE.match(value)
    if not match:
        raise HTTPException(400, detail=f"Invalid statsPeriod: {value!r}")
    amount, unit = match.groups()
    return timedelta(**{_PERIOD_UNITS[unit]: int(amount)})


def parse_query(query: str) -> tuple[list[str], list[str]]:
    """Split a Sentry search query into ``is:`` statuses and free-text terms."""
    statuses, terms = [], []
    for token in query.split():
        if token.startswith("is:"):
            statuses.append(token[3:])
        else:
            terms.append(token)
    return statuses, terms


def _get_issue(db: Session, issue_id: str) -> Issue:
    issue = db.get(Issue, int(issue_id)) if issue_id.isdigit() else None
    if issue is None:
        raise HTTPException(404, detail="The requested resource does not exist")
    return issue


@router.get("/projects/{org}/{project}/issues/")
def list_project_issues(
    org: str,
    project: str,
    request: Request,
    response: Response,
    statsPeriod: str | None = Query(default="24h"),  # noqa: N803 - Sentry param name
    query: str = Query(default="is:unresolved"),
    sort: str = Query(default="date"),
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = None,
    db: Session = Depends(get_db),
) -> list[dict]:
    proj = db.scalar(select(Project).where(Project.org_slug == org, Project.slug == project))
    if proj is None:
        raise HTTPException(404, detail="The requested resource does not exist")

    stmt = select(Issue).where(Issue.project_id == proj.id)
    period = parse_stats_period(statsPeriod)
    if period:
        stmt = stmt.where(Issue.last_seen >= datetime.now(timezone.utc) - period)
    statuses, terms = parse_query(query)
    if statuses:
        stmt = stmt.where(Issue.status.in_(statuses))
    for term in terms:
        stmt = stmt.where(Issue.title.ilike(f"%{term}%"))
    stmt = stmt.order_by(_SORTS.get(sort, _SORTS["date"]), Issue.id)

    offset = parse_cursor(cursor)
    rows = list(db.scalars(stmt.offset(offset).limit(limit + 1)))
    set_link_header(request, response, offset, limit, has_more=len(rows) > limit)
    base = get_settings().frontend_base_url
    return [issue_to_api(issue, base) for issue in rows[:limit]]


@router.get("/issues/{issue_id}/")
def get_issue(issue_id: str, db: Session = Depends(get_db)) -> dict:
    return issue_to_api(_get_issue(db, issue_id), get_settings().frontend_base_url)


@router.put("/issues/{issue_id}/")
def update_issue(issue_id: str, body: IssueUpdate, db: Session = Depends(get_db)) -> dict:
    issue = _get_issue(db, issue_id)
    issue.status = "resolved" if body.status == "resolvedInNextRelease" else body.status
    issue.status_details = body.statusDetails
    db.commit()
    db.refresh(issue)
    return issue_to_api(issue, get_settings().frontend_base_url)


@router.get("/issues/{issue_id}/events/latest/")
def latest_event(issue_id: str, db: Session = Depends(get_db)) -> dict:
    issue = _get_issue(db, issue_id)
    event = db.scalar(
        select(Event).where(Event.issue_id == issue.id).order_by(Event.timestamp.desc(), Event.id.desc())
    )
    if event is None:
        raise HTTPException(404, detail="No events for this issue")
    return event_to_api(event)


@router.get("/issues/{issue_id}/events/")
def list_issue_events(
    issue_id: str,
    request: Request,
    response: Response,
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = None,
    db: Session = Depends(get_db),
) -> list[dict]:
    issue = _get_issue(db, issue_id)
    offset = parse_cursor(cursor)
    rows = list(db.scalars(
        select(Event).where(Event.issue_id == issue.id)
        .order_by(Event.timestamp.desc(), Event.id.desc()).offset(offset).limit(limit + 1)
    ))
    set_link_header(request, response, offset, limit, has_more=len(rows) > limit)
    return [event_summary_to_api(e) for e in rows[:limit]]


@router.get("/organizations/{org}/issues/")
def list_org_issues(
    org: str,
    statsPeriod: str | None = Query(default=None),  # noqa: N803
    query: str = Query(default=""),
    sort: str = Query(default="date"),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[dict]:
    """All issues across an org's projects (used by the UI)."""
    stmt = select(Issue).join(Project).where(Project.org_slug == org)
    period = parse_stats_period(statsPeriod)
    if period:
        stmt = stmt.where(Issue.last_seen >= datetime.now(timezone.utc) - period)
    statuses, terms = parse_query(query)
    if statuses:
        stmt = stmt.where(Issue.status.in_(statuses))
    for term in terms:
        stmt = stmt.where(Issue.title.ilike(f"%{term}%"))
    stmt = stmt.order_by(_SORTS.get(sort, _SORTS["date"]), Issue.id).limit(limit)
    base = get_settings().frontend_base_url
    return [issue_to_api(issue, base) for issue in db.scalars(stmt)]


