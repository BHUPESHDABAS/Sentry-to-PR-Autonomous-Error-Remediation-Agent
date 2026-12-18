"""Unified diff helpers."""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

_HUNK_FILE_RE = re.compile(r"^\+\+\+ b/(.+)$", re.MULTILINE)


def make_unified_diff(path: str, before: str, after: str) -> str:
    """A git-apply compatible diff for one file (a/ b/ prefixes)."""
    diff = difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                fromfile=f"a/{path}", tofile=f"b/{path}")
    text = "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                   for line in diff)
    return text


@dataclass(frozen=True)
class DiffStats:
    files: list[str]
    added: int
    removed: int

    @property
    def changed(self) -> int:
        return self.added + self.removed


def diff_stats(patch: str) -> DiffStats:
    added = removed = 0
    for line in patch.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            added += 1
        elif line.startswith("-") and not line.startswith("---"):
            removed += 1
    return DiffStats(files=_HUNK_FILE_RE.findall(patch), added=added, removed=removed)
