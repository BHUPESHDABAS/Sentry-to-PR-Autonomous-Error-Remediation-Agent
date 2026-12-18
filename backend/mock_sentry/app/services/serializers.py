"""Render models in Sentry's public API wire format.

Issue and event responses use the field names of the real Sentry API
(camelCase, ``entries`` with an ``exception`` entry, tags as a list) so an
API client written against this mock works against sentry.io unchanged.
Events also carry the spec's flat fields (``issue_id``, ``project``,
``exception``) for convenience.
"""
from __future__ import annotations

from datetime import datetime

from app.models import Event, Issue, StackFrame


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.isoformat().replace("+00:00", "Z")


def issue_permalink(base_url: str, issue: Issue) -> str:
    return f"{base_url.rstrip('/')}/issues/{issue.id}"


def project_to_api(project) -> dict:
    return {
        "id": str(project.id),
        "slug": project.slug,
        "name": project.name,
        "platform": project.platform,
        "organization": {"slug": project.org_slug},
        "dateCreated": iso(project.date_created),
    }


def issue_to_api(issue: Issue, permalink_base: str) -> dict:
    project = issue.project
    return {
        "id": str(issue.id),
        "shortId": issue.short_id,
        "title": issue.title,
        "culprit": issue.culprit,
        "permalink": issue_permalink(permalink_base, issue),
        "level": issue.level,
        "status": issue.status,
        "statusDetails": issue.status_details or {},
        "isPublic": False,
        "platform": project.platform,
        "project": {"id": str(project.id), "name": project.name, "slug": project.slug},
        "type": "error",
        "metadata": {
            "type": issue.exc_type,
            "value": issue.exc_value,
            "filename": issue.filename,
            "function": issue.function,
        },
        "count": str(issue.times_seen),
        "userCount": 0,
        "firstSeen": iso(issue.first_seen),
        "lastSeen": iso(issue.last_seen),
    }


def _frame_api(frame: StackFrame) -> dict:
    context: list[list] = []
    if frame.lineno is not None:
        start = frame.lineno - len(frame.pre_context or [])
        lines = [*(frame.pre_context or []), frame.context_line or "", *(frame.post_context or [])]
        context = [[start + i, line] for i, line in enumerate(lines)]
    return {
        "filename": frame.filename,
        "absPath": frame.abs_path,
        "module": frame.module,
        "function": frame.function,
        "lineNo": frame.lineno,
        "colNo": frame.colno,
        "context": context,
        "inApp": frame.in_app,
        "vars": frame.vars,
    }


def _frame_ingest_shape(frame: StackFrame) -> dict:
    return {
        "filename": frame.filename,
        "abs_path": frame.abs_path,
        "module": frame.module,
        "function": frame.function,
        "lineno": frame.lineno,
        "context_line": frame.context_line,
        "pre_context": frame.pre_context or [],
        "post_context": frame.post_context or [],
        "in_app": frame.in_app,
        "vars": frame.vars,
    }


def _frames_by_exception(event: Event) -> dict[int, list[StackFrame]]:
    grouped: dict[int, list[StackFrame]] = {}
    for frame in event.frames:
        grouped.setdefault(frame.exception_index, []).append(frame)
    return grouped


def event_to_api(event: Event) -> dict:
    grouped = _frames_by_exception(event)
    api_values, flat_values = [], []
    for index, exc in enumerate(event.exceptions or []):
        frames = grouped.get(index, [])
        api_values.append(
            {
                "type": exc.get("type"),
                "value": exc.get("value"),
                "module": exc.get("module"),
                "mechanism": exc.get("mechanism"),
                "stacktrace": {"frames": [_frame_api(f) for f in frames]},
            }
        )
        flat_values.append(
            {
                "type": exc.get("type"),
                "value": exc.get("value"),
                "stacktrace": {"frames": [_frame_ingest_shape(f) for f in frames]},
            }
        )
    issue = event.issue
    return {
        # Sentry API fields
        "id": event.event_id,
        "eventID": event.event_id,
        "groupID": str(event.issue_id),
        "projectID": str(event.project_id),
        "title": event.title,
        "message": event.message,
        "culprit": issue.culprit if issue else "",
        "platform": event.platform,
        "dateCreated": iso(event.timestamp),
        "dateReceived": iso(event.received),
        "tags": [{"key": k, "value": v} for k, v in sorted((event.tags or {}).items())],
        "entries": [{"type": "exception", "data": {"values": api_values, "hasSystemFrames": True}}],
        "contexts": event.contexts or {},
        "context": event.extra or {},
        "metadata": {
            "type": issue.exc_type if issue else None,
            "value": issue.exc_value if issue else None,
            "filename": issue.filename if issue else None,
            "function": issue.function if issue else None,
        },
        # Spec convenience fields (flat, snake_case)
        "issue_id": str(event.issue_id),
        "project": issue.project.slug if issue else None,
        "level": event.level,
        "timestamp": iso(event.timestamp),
        "exception": {"values": flat_values},
    }


def event_summary_to_api(event: Event) -> dict:
    return {
        "id": event.event_id,
        "eventID": event.event_id,
        "groupID": str(event.issue_id),
        "title": event.title,
        "dateCreated": iso(event.timestamp),
        "tags": [{"key": k, "value": v} for k, v in sorted((event.tags or {}).items())],
    }
