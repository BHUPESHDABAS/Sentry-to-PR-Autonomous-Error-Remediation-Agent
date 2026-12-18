"""Live check against a running mock Sentry with the seeded bugs.

For every seeded bug the first code chunk must be the buggy function: this
is the non-RAG equivalent of "buggy function in top-k". Skipped when the mock
is not running or the repo map is not seeded.
"""
import json

import httpx
import pytest

from agent.clients.sentry_client import SentryClient
from agent.core import database
from agent.core.config import get_settings
from agent.repos.code_context import build_code_context
from agent.repos.workspace import RepoWorkspace
from agent.services.repo_map import UnknownProjectError, get_repo_spec

MANIFEST = json.loads((get_settings().project_root / "eval" / "seeded_bugs.json").read_text())


def _live():
    try:
        return httpx.get(f"{get_settings().sentry_base_url}/health", timeout=1).status_code == 200
    except httpx.HTTPError:
        return False


@pytest.mark.skipif(not _live(), reason="mock Sentry not running")
def test_buggy_function_is_first_chunk_for_all_seeded_bugs():
    database.configure("postgresql://sentry:sentry@localhost:5432/agent")
    sentry, ws = SentryClient(), RepoWorkspace()
    hits, misses = 0, []
    with database.session_scope() as db:
        for bug in MANIFEST["bugs"]:
            issues = [i for i in sentry.list_issues(bug["project"], stats_period="", query="")
                      if i.metadata.get("function") == bug["function"]]
            assert issues, f"{bug['id']} not in mock Sentry; run make seed"
            try:
                spec = get_repo_spec(db, bug["project"])
            except UnknownProjectError:
                pytest.skip("repo map not seeded")
            chunks = build_code_context(ws.ensure(spec).path, sentry.latest_event(issues[0].id))
            first = chunks[0]
            if (first.path, first.symbol) == (bug["path"], bug["function"]):
                hits += 1
            else:
                misses.append((bug["id"], first.path, first.symbol))
    database.configure("sqlite://")
    assert not misses and hits == 15, misses
