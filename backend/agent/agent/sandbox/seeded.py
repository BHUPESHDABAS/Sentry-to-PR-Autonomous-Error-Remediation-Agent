"""Seeded-bug fixtures for sandbox checks and evaluation (eval/seeded_bugs.json).

Builds, from the manifest alone: a deterministic reproducing test, the
known-good patch and a known-bad patch. The LLM test writer replaces the
reproducing test in later phases; these are the ground truth.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from agent.core.config import get_settings
from agent.repos.patches import make_unified_diff


@dataclass(frozen=True)
class SeededBug:
    id: str
    project: str
    module: str
    function: str
    path: str
    args: list
    expect: str
    fix_old: str
    fix_new: str

    @property
    def test_path(self) -> str:
        return f"tests/test_repro_{self.id.lower().replace('-', '_')}.py"


def load_seeded_bugs(path: Path | None = None) -> list[SeededBug]:
    path = path or get_settings().project_root / "eval" / "seeded_bugs.json"
    raw = json.loads(path.read_text())
    return [SeededBug(id=b["id"], project=b["project"], module=b["module"], function=b["function"],
                      path=b["path"], args=b["args"], expect=b["expect"],
                      fix_old=b["fix"]["old"], fix_new=b["fix"]["new"]) for b in raw["bugs"]]


def _literal(value: Any) -> str:
    if isinstance(value, dict) and set(value) == {"$datetime"}:
        dt = datetime.fromisoformat(value["$datetime"])
        return f"datetime.fromisoformat({dt.isoformat()!r})"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{k!r}: {_literal(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_literal(v) for v in value) + "]"
    return repr(value)


def reproducing_test(bug: SeededBug) -> str:
    args = ", ".join(_literal(a) for a in bug.args)
    return (
        f'"""Reproduces {bug.id}: {bug.function} raised {bug.expect} in production."""\n'
        f"from datetime import datetime\n\n"
        f"from {bug.module} import {bug.function}\n\n\n"
        f"def test_{bug.id.lower().replace('-', '_')}_does_not_raise():\n"
        f"    {bug.function}({args})\n"
    )


def good_patch(bug: SeededBug, repo: Path) -> str:
    source = (repo / bug.path).read_text()
    assert source.count(bug.fix_old) == 1, f"{bug.id}: fix anchor not unique"
    return make_unified_diff(bug.path, source, source.replace(bug.fix_old, bug.fix_new))


def noop_patch(bug: SeededBug, repo: Path) -> str:
    """Applies cleanly but fixes nothing: a comment above the buggy function."""
    source = (repo / bug.path).read_text()
    anchor = f"def {bug.function}("
    return make_unified_diff(bug.path, source,
                             source.replace(anchor, f"# TODO: harden {bug.function}\n{anchor}", 1))
