"""project_repo_map: seeding and lookup."""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from agent.core.config import get_settings
from agent.models import ProjectRepoMap
from agent.repos.local_remotes import publish_local_remote
from agent.repos.workspace import RepoSpec

DEFAULT_SEED = Path(__file__).resolve().parents[2] / "config" / "repo_map.json"


class UnknownProjectError(LookupError):
    pass


def seed_repo_map(db: Session, *, local: bool, seed_file: Path = DEFAULT_SEED,
                  force_remotes: bool = False) -> list[ProjectRepoMap]:
    settings = get_settings()
    rows = []
    for entry in json.loads(seed_file.read_text())["projects"]:
        clone_url = None
        if local:
            bare = publish_local_remote(settings.project_root / entry["source_dir"],
                                        settings.local_remotes_dir, entry["project"],
                                        entry["default_branch"], force=force_remotes)
            clone_url = str(bare)
        row = db.get(ProjectRepoMap, entry["project"]) or ProjectRepoMap(project=entry["project"])
        row.github_repo = entry["github_repo"]
        row.default_branch = entry["default_branch"]
        row.language = entry["language"]
        row.test_command = entry["test_command"]
        row.clone_url = clone_url
        db.add(row)
        rows.append(row)
    db.flush()
    return rows


def get_repo_spec(db: Session, project: str) -> RepoSpec:
    row = db.get(ProjectRepoMap, project)
    if row is None:
        raise UnknownProjectError(f"project {project!r} is not in project_repo_map")
    return RepoSpec.from_mapping(row)
