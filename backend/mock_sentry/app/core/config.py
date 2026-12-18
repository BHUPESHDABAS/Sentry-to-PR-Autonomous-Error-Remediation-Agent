"""Runtime settings, read once from the environment."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

_DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[4]


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv("MOCK_SENTRY_DATABASE_URL")
        or os.getenv("DATABASE_URL", "sqlite:///./mock_sentry.db")
    )
    # Empty means the mock accepts unauthenticated requests (local demo).
    auth_token: str = field(default_factory=lambda: os.getenv("SENTRY_AUTH_TOKEN", ""))
    public_base_url: str = field(
        default_factory=lambda: os.getenv("MOCK_SENTRY_PUBLIC_URL", "http://localhost:8000")
    )
    frontend_base_url: str = field(
        default_factory=lambda: os.getenv("FRONTEND_BASE_URL", "http://localhost:5173")
    )
    cors_origins: list[str] = field(
        default_factory=lambda: _split(
            os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        )
    )
    # Root holding target_repos/ and eval/seeded_bugs.json (used by the seeder).
    project_root: Path = field(
        default_factory=lambda: Path(os.getenv("PROJECT_ROOT", str(_DEFAULT_PROJECT_ROOT)))
    )

    @property
    def manifest_path(self) -> Path:
        return self.project_root / "eval" / "seeded_bugs.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()
