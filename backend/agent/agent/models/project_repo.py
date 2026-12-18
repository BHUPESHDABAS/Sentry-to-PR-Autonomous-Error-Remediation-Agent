from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from agent.core.database import Base


class ProjectRepoMap(Base):
    """Which repository an error-tracker project's code lives in (seeded by hand)."""

    __tablename__ = "project_repo_map"

    project: Mapped[str] = mapped_column(String(100), primary_key=True)
    github_repo: Mapped[str] = mapped_column(String(200))          # owner/name
    default_branch: Mapped[str] = mapped_column(String(100), default="main")
    language: Mapped[str] = mapped_column(String(30), default="python")
    test_command: Mapped[str] = mapped_column(Text, default="python -m pytest -q")
    # Optional override of where to clone from (local bare repo in dev);
    # empty means https://github.com/{github_repo}.git
    clone_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    def to_dict(self) -> dict:
        return {
            "project": self.project,
            "github_repo": self.github_repo,
            "default_branch": self.default_branch,
            "language": self.language,
            "test_command": self.test_command,
            "clone_url": self.clone_url,
        }
