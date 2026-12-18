"""Publish target_repos/<dir> as local bare git repos for offline development.

The agent then clones them like any remote; switching to GitHub later only
changes project_repo_map.clone_url.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from agent.repos.git import git

_IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc")


def publish_local_remote(src: Path, remotes_dir: Path, name: str, branch: str = "main",
                         force: bool = False) -> Path:
    bare = remotes_dir / f"{name}.git"
    if bare.exists():
        if not force:
            return bare
        shutil.rmtree(bare)
    remotes_dir.mkdir(parents=True, exist_ok=True)
    git("init", "--quiet", "--bare", f"--initial-branch={branch}", str(bare))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / name
        shutil.copytree(src, work, ignore=_IGNORE)
        git("init", "--quiet", f"--initial-branch={branch}", cwd=work)
        git("add", "-A", cwd=work)
        git("-c", "user.name=sentry-to-pr", "-c", "user.email=bot@sentry-to-pr.local",
            "commit", "--quiet", "-m", "Initial import", cwd=work)
        git("push", "--quiet", str(bare), f"{branch}:{branch}", cwd=work)
    return bare
