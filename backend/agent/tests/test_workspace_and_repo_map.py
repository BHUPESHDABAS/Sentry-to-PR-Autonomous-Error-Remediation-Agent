import json

import pytest

from agent.repos.git import git
from agent.repos.local_remotes import publish_local_remote
from agent.repos.workspace import RepoSpec, RepoWorkspace
from agent.services import repo_map


def _make_source(tmp_path):
    src = tmp_path / "src"
    (src / "pkg").mkdir(parents=True)
    (src / "pkg" / "mod.py").write_text("X = 1\n")
    (src / "pkg" / "__pycache__").mkdir()
    (src / "pkg" / "__pycache__" / "junk.pyc").write_text("x")
    return src


def test_clone_then_reset_discards_local_changes(tmp_path):
    bare = publish_local_remote(_make_source(tmp_path), tmp_path / "remotes", "svc")
    spec = RepoSpec(project="svc", github_repo="o/svc", clone_url=str(bare))
    ws = RepoWorkspace(root=tmp_path / "repos", token="")

    first = ws.ensure(spec)
    assert (first.path / "pkg" / "mod.py").read_text() == "X = 1\n"
    assert not (first.path / "pkg" / "__pycache__").exists()

    (first.path / "pkg" / "mod.py").write_text("X = 2\n")       # dirty tracked file
    (first.path / "scratch.txt").write_text("tmp")              # untracked file
    second = ws.ensure(spec)
    assert second.head_sha == first.head_sha
    assert (second.path / "pkg" / "mod.py").read_text() == "X = 1\n"
    assert not (second.path / "scratch.txt").exists()


def test_github_url_and_token_never_persisted(tmp_path):
    spec = RepoSpec(project="p", github_repo="owner/name")
    assert spec.remote_url == "https://github.com/owner/name.git"
    bare = publish_local_remote(_make_source(tmp_path), tmp_path / "remotes", "svc")
    ws = RepoWorkspace(root=tmp_path / "repos", token="secret-token")
    checkout = ws.ensure(RepoSpec(project="svc", github_repo="o/svc", clone_url=str(bare)))
    assert "secret-token" not in (checkout.path / ".git" / "config").read_text()


def test_seed_and_lookup(db, tmp_path, monkeypatch):
    seed = tmp_path / "map.json"
    seed.write_text(json.dumps({"projects": [{
        "project": "orders-service", "github_repo": "o/orders", "default_branch": "main",
        "language": "python", "test_command": "pytest -q", "source_dir": "target_repos/orders_service"}]}))
    repo_map.seed_repo_map(db, local=False, seed_file=seed)
    spec = repo_map.get_repo_spec(db, "orders-service")
    assert spec.github_repo == "o/orders" and spec.test_command == "pytest -q" and spec.clone_url is None
    with pytest.raises(repo_map.UnknownProjectError):
        repo_map.get_repo_spec(db, "nope")
