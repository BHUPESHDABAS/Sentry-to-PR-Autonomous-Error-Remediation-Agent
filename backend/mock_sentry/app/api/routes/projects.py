from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_token
from app.core.database import get_db
from app.models import Project
from app.services.serializers import project_to_api

router = APIRouter(prefix="/api/0", tags=["projects"], dependencies=[Depends(require_token)])


@router.get("/organizations/{org}/projects/")
def list_projects(org: str, db: Session = Depends(get_db)) -> list[dict]:
    projects = db.scalars(select(Project).where(Project.org_slug == org).order_by(Project.slug))
    return [project_to_api(p) for p in projects]
