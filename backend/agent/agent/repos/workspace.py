"""Working copies of target repos, one per project, reset to the default branch."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from agent.core.config import get_settings
from agent.repos.git import git


@dataclass(frozen=True)
class RepoSpec:
    project: str
    github_repo: str
    default_branch: str = "main"
    language: str = "python"
    test_command: str = "python -m pytest -q"
    clone_url: str | None = None

    @property
    def remote_url(self) -> str:
        return self.clone_url or f"https://github.com/{self.github_repo}.git"

    @classmethod
    def from_mapping(cls, mapping) -> "RepoSpec":
        return cls(project=mapping.project, github_repo=mapping.github_repo,
                   default_branch=mapping.default_branch, language=mapping.language,
                   test_command=mapping.test_command, clone_url=mapping.clone_url)


@dataclass(frozen=True)
class Checkout:
    spec: RepoSpec
    path: Path
    head_sha: str


class RepoWorkspace:
    def __init__(self, root: Path | None = None, token: str | None = None) -> None:
        settings = get_settings()
        self.root = root or settings.repos_dir
        self.token = settings.github_token if token is None else token

    def path_for(self, spec: RepoSpec) -> Path:
        return self.root / spec.project

    def ensure(self, spec: RepoSpec) -> Checkout:
        """Clone on first use, otherwise fetch and hard-reset to origin/<default_branch>."""
        path = self.path_for(spec)
        url, branch = spec.remote_url, spec.default_branch
        if not (path / ".git").exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            git("clone", "--quiet", "--branch", branch, url, str(path), url=url, token=self.token)
        else:
            git("remote", "set-url", "origin", url, cwd=path)
            git("fetch", "--quiet", "origin", branch, cwd=path, url=url, token=self.token)
            git("checkout", "--quiet", "-B", branch, f"origin/{branch}", cwd=path)
            git("reset", "--quiet", "--hard", f"origin/{branch}", cwd=path)
            git("clean", "-fdxq", cwd=path)
        return Checkout(spec=spec, path=path, head_sha=git("rev-parse", "HEAD", cwd=path))
