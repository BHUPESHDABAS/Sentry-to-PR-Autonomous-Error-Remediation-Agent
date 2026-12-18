"""The seeded bugs are real: each trigger raises, each known fix cures it."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.services.seeding import build_bug_events, load_manifest, run_trigger

MANIFEST = load_manifest(get_settings().manifest_path)
ROOT = get_settings().project_root
REAL_BUGS = [b for b in MANIFEST.bugs if not b.is_noise]


def test_manifest_has_15_bugs_across_3_repos():
    assert len(REAL_BUGS) == 15
    assert {b.project for b in REAL_BUGS} == {"orders-service", "billing-service", "auth-service"}
    assert all(b.fix for b in REAL_BUGS)


@pytest.mark.parametrize("bug", MANIFEST.bugs, ids=lambda b: b.id)
def test_trigger_produces_real_traceback(bug):
    [event] = build_bug_events(bug, MANIFEST, ROOT, occurrences=1)
    exc = event["exception"]["values"][-1]
    assert exc["type"] == bug.expect
    frames = exc["stacktrace"]["frames"]
    app_frames = [f for f in frames if f["in_app"]]
    culprit = app_frames[-1]
    assert culprit["filename"] == bug.path
    assert culprit["function"] == bug.function
    # Line number and context line come from the real source file.
    source = (MANIFEST.repo_dir(ROOT, bug.project) / bug.path).read_text().splitlines()
    assert source[culprit["lineno"] - 1] == culprit["context_line"]
    # No harness (seeder/test) frames leak into the event.
    assert not any("seeding.py" in f["filename"] or "test_" in f["filename"] for f in frames)


@pytest.mark.parametrize("bug", REAL_BUGS, ids=lambda b: b.id)
def test_known_fix_cures_bug_and_keeps_suite_green(bug, tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(MANIFEST.repo_dir(ROOT, bug.project), repo,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    target = repo / bug.path
    source = target.read_text()
    assert source.count(bug.fix["old"]) == 1, "fix anchor must be unique"
    target.write_text(source.replace(bug.fix["old"], bug.fix["new"]))

    assert run_trigger(repo, bug.module, bug.function, bug.args) is None
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                            cwd=repo, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_seed_all_endpoint(client):
    resp = client.post("/api/mock/seed-all")
    assert resp.status_code == 200, resp.text
    seeded = resp.json()["seeded"]
    assert len(seeded) == 17
    issues = client.get("/api/0/organizations/acme/issues/", params={"statsPeriod": "24h"}).json()
    assert len(issues) == 17  # each bug groups into exactly one issue
    total = sum(int(i["count"]) for i in issues)
    assert total == sum(b.occurrences for b in MANIFEST.bugs)


def test_fire_one_bug(client):
    resp = client.post("/api/mock/seeded-bugs/AUTH-3/fire", params={"occurrences": 2})
    assert resp.status_code == 200
    issue_id = resp.json()["issue_id"]
    event = client.get(f"/api/0/issues/{issue_id}/events/latest/").json()
    assert event["title"] == "IndexError: list index out of range"
    assert client.post("/api/mock/seeded-bugs/NOPE/fire").status_code == 404
