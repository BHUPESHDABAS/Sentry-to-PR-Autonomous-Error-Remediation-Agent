"""Event ingestion (stands in for the SDK's store/envelope endpoint)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import require_token
from app.core.database import get_db
from app.schemas.event import EventIn
from app.services.ingest import ingest_event

router = APIRouter(prefix="/api/0", tags=["events"], dependencies=[Depends(require_token)])


@router.post("/projects/{org}/{project}/events/", status_code=status.HTTP_201_CREATED)
def post_event(org: str, project: str, payload: EventIn, db: Session = Depends(get_db)) -> dict:
    event = ingest_event(db, org, project, payload)
    return {"id": event.event_id, "issue_id": str(event.issue_id)}
