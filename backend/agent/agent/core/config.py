"""Agent settings from the environment (and the repo-root .env, if present)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[4]
load_dotenv(PROJECT_ROOT / ".env", override=False)


def env(*names: str, default: str = "") -> str:
    """First non-empty value among ``names`` (case variants are tried too)."""
    for name in names:
        for candidate in (name, name.lower()):
            value = os.getenv(candidate)
            if value:
                return value.strip()
    return default


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: env(
        "AGENT_DATABASE_URL", "DATABASE_URL",
        default="postgresql://sentry:sentry@localhost:5432/agent"))

    sentry_base_url: str = field(default_factory=lambda: env("SENTRY_BASE_URL", default="http://localhost:8000"))
    sentry_auth_token: str = field(default_factory=lambda: env("SENTRY_AUTH_TOKEN"))
    sentry_org: str = field(default_factory=lambda: env("SENTRY_ORG", default="acme"))

    github_token: str = field(default_factory=lambda: env("GITHUB_TOKEN"))
    anthropic_api_key: str = field(default_factory=lambda: env("ANTHROPIC_API_KEY"))

    max_issues_per_run: int = field(default_factory=lambda: int(env("MAX_ISSUES_PER_RUN", default="5")))
    max_attempts: int = field(default_factory=lambda: int(env("MAX_ATTEMPTS", default="3")))
    run_cost_cap_usd: float = field(default_factory=lambda: float(env("RUN_COST_CAP_USD", default="5")))

    project_root: Path = PROJECT_ROOT
    workdir: Path = field(default_factory=lambda: Path(env("AGENT_WORKDIR", default=str(PROJECT_ROOT / "workdirs"))))

    @property
    def repos_dir(self) -> Path:
        return self.workdir / "repos"

    @property
    def local_remotes_dir(self) -> Path:
        return self.workdir / "remotes"


@lru_cache
def get_settings() -> Settings:
    return Settings()
