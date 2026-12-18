"""Mock-only endpoints (not part of the Sentry API): seeded bugs and reset.

``fire`` runs a seeded bug's real code path on the server and ingests the
real traceback, exactly like scripts/seed_errors.py does over HTTP.
"""
from __future__ import annotations

import random
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.api.deps import require_token
from app.core.config import get_settings
from app.core.database import get_db
from app.models import Event, Issue, Project, StackFrame
from app.schemas.event import EventIn
from app.services.ingest import ingest_event
from app.services.seeding import Manifest, build_bug_events, load_manifest

router = APIRouter(prefix="/api/mock", tags=["mock"], dependencies=[Depends(require_token)])


@lru_cache
def _manifest() -> Manifest:
    path = get_settings().manifest_path
    if not path.exists():
        raise HTTPException(503, detail=f"Seed manifest not found at {path}")
    return load_manifest(path)


@router.get("/seeded-bugs")
def list_seeded_bugs() -> dict:
    manifest = _manifest()
    return {"org": manifest.org, "bugs": [b.to_api() for b in manifest.bugs]}


@router.post("/seeded-bugs/{bug_id}/fire")
def fire_seeded_bug(
    bug_id: str,
    occurrences: int = Query(default=1, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict:
    manifest = _manifest()
    bug = manifest.get(bug_id)
    if bug is None:
        raise HTTPException(404, detail=f"Unknown seeded bug {bug_id}")
    return _ingest_bug(db, manifest, bug.id, occurrences)


@router.post("/seed-all")
def seed_all(
    include_noise: bool = True,
    seed: int = 42,
    db: Session = Depends(get_db),
) -> dict:
    manifest = _manifest()
    rng = random.Random(seed)
    results = [
        _ingest_bug(db, manifest, bug.id, None, rng)
        for bug in manifest.bugs
        if include_noise or not bug.is_noise
    ]
    return {"seeded": results}


@router.post("/reset")
def reset(db: Session = Depends(get_db)) -> dict:
    for model in (StackFrame, Event, Issue, Project):
        db.execute(delete(model))
    db.commit()
    return {"ok": True}


def _ingest_bug(db: Session, manifest: Manifest, bug_id: str, occurrences: int | None,
                rng: random.Random | None = None) -> dict:
    bug = manifest.get(bug_id)
    assert bug is not None
    try:
        payloads = build_bug_events(bug, manifest, get_settings().project_root,
                                    occurrences=occurrences, rng=rng)
    except RuntimeError as exc:
        raise HTTPException(409, detail=str(exc)) from exc
    issue_id = None
    for payload in payloads:
        try:
            event = ingest_event(db, manifest.org, bug.project, EventIn.model_validate(payload))
        except ValidationError as exc:
            raise HTTPException(500, detail=f"{bug.id}: generated invalid event: {exc}") from exc
        issue_id = str(event.issue_id)
    return {"bug": bug.id, "project": bug.project, "issue_id": issue_id, "events": len(payloads)}
