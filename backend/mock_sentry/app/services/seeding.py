"""Trigger the seeded bugs in target_repos/ and turn the real exceptions into
Sentry events.

Nothing here fabricates a stack trace: each trigger imports the sample app,
calls the buggy function with inputs that hit the bug, and the resulting
traceback (frames, line numbers, source context, locals) is converted the way
a Sentry SDK would convert it.
"""
from __future__ import annotations

import importlib
import json
import linecache
import os
import random
import sys
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import TracebackType
from typing import Any

CONTEXT_LINES = 5
MAX_VAR_REPR = 200

_import_lock = threading.Lock()


@dataclass(frozen=True)
class SeededBug:
    id: str
    project: str
    category: str
    module: str
    function: str
    path: str
    args: list
    expect: str
    occurrences: int
    is_noise: bool
    fix: dict | None

    def to_api(self) -> dict:
        return {
            "id": self.id,
            "project": self.project,
            "category": self.category,
            "module": self.module,
            "function": self.function,
            "path": self.path,
            "expectedException": self.expect,
            "occurrences": self.occurrences,
            "isNoise": self.is_noise,
        }


@dataclass(frozen=True)
class Manifest:
    org: str
    projects: dict[str, dict]
    bugs: list[SeededBug]

    def get(self, bug_id: str) -> SeededBug | None:
        return next((b for b in self.bugs if b.id == bug_id), None)

    def repo_dir(self, project_root: Path, project: str) -> Path:
        return project_root / self.projects[project]["repo_dir"]

    def release(self, project: str) -> str:
        return self.projects[project].get("release", "")


def load_manifest(path: Path) -> Manifest:
    raw = json.loads(path.read_text())
    bugs = [
        SeededBug(
            id=b["id"], project=b["project"], category=b["category"], module=b["module"],
            function=b["function"], path=b["path"], args=b["args"], expect=b["expect"],
            occurrences=b.get("occurrences", 1), is_noise=is_noise, fix=b.get("fix"),
        )
        for key, is_noise in (("bugs", False), ("noise", True))
        for b in raw.get(key, [])
    ]
    return Manifest(org=raw["org"], projects=raw["projects"], bugs=bugs)


# --------------------------------------------------------------------------- triggers

def decode_args(value: Any) -> Any:
    """JSON args with ``{"$datetime": iso}`` markers for datetimes."""
    if isinstance(value, dict):
        if set(value) == {"$datetime"}:
            return datetime.fromisoformat(value["$datetime"])
        return {k: decode_args(v) for k, v in value.items()}
    if isinstance(value, list):
        return [decode_args(v) for v in value]
    return value


def _purge_package(package: str) -> None:
    for name in list(sys.modules):
        if name == package or name.startswith(package + "."):
            del sys.modules[name]


def run_trigger(repo_dir: Path, module: str, function: str, args: list) -> BaseException | None:
    """Import ``module`` from ``repo_dir`` fresh and call ``function(*args)``.

    Returns the exception raised, or None if the call succeeded.
    """
    package = module.split(".")[0]
    with _import_lock:
        sys.path.insert(0, str(repo_dir))
        _purge_package(package)
        try:
            fn = getattr(importlib.import_module(module), function)
            fn(*decode_args(args))
        except Exception as exc:  # noqa: BLE001 - we want whatever the bug raises
            return exc
        finally:
            sys.path.remove(str(repo_dir))
            _purge_package(package)
    return None


# --------------------------------------------------------------------- event builder

def _safe_repr(value: Any) -> str:
    try:
        text = repr(value)
    except Exception:  # noqa: BLE001
        text = f"<unrepresentable {type(value).__name__}>"
    return text if len(text) <= MAX_VAR_REPR else text[: MAX_VAR_REPR - 3] + "..."


def _relative_filename(abs_path: str, repo_dir: Path) -> tuple[str, bool]:
    """Repo-relative path for in-app frames, sys.path-relative otherwise (like the SDK)."""
    path = Path(abs_path).resolve()
    try:
        return path.relative_to(repo_dir.resolve()).as_posix(), True
    except ValueError:
        pass
    best = None
    for entry in sys.path:
        if not entry:
            continue
        try:
            rel = path.relative_to(Path(entry).resolve()).as_posix()
        except (ValueError, OSError):
            continue
        if best is None or len(rel) < len(best):
            best = rel
    return best or path.name, False


def _frames(tb: TracebackType | None, repo_dir: Path) -> list[dict]:
    frames: list[dict] = []
    seen_app = False
    while tb is not None:
        frame, lineno = tb.tb_frame, tb.tb_lineno
        abs_path = frame.f_code.co_filename
        filename, in_app = _relative_filename(abs_path, repo_dir)
        # Drop the harness frames that called into the app (the seeder itself).
        if in_app:
            seen_app = True
        if seen_app:
            linecache.checkcache(abs_path)
            pre = [linecache.getline(abs_path, n).rstrip("\n")
                   for n in range(max(1, lineno - CONTEXT_LINES), lineno)]
            post = [linecache.getline(abs_path, n).rstrip("\n")
                    for n in range(lineno + 1, lineno + 1 + CONTEXT_LINES)]
            while post and post[-1] == "":
                post.pop()
            frames.append({
                "filename": filename,
                "abs_path": abs_path,
                "module": frame.f_globals.get("__name__"),
                "function": frame.f_code.co_name,
                "lineno": lineno,
                "context_line": linecache.getline(abs_path, lineno).rstrip("\n"),
                "pre_context": pre,
                "post_context": post,
                "in_app": in_app,
                "vars": {k: _safe_repr(v) for k, v in frame.f_locals.items()
                         if not k.startswith("__")},
            })
        tb = tb.tb_next
    return frames


def _exception_chain(exc: BaseException) -> list[BaseException]:
    chain, seen = [], set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        chain.append(current)
        current = current.__cause__ or (
            None if current.__suppress_context__ else current.__context__
        )
    return list(reversed(chain))  # Sentry: oldest first


def event_from_exception(
    exc: BaseException,
    repo_dir: Path,
    *,
    project: str,
    release: str = "",
    environment: str = "production",
    timestamp: datetime | None = None,
    extra_tags: dict[str, str] | None = None,
) -> dict:
    values = []
    for item in _exception_chain(exc):
        values.append({
            "type": type(item).__name__,
            "value": str(item),
            "module": type(item).__module__ if type(item).__module__ != "builtins" else None,
            "mechanism": {"type": "generic", "handled": False},
            "stacktrace": {"frames": _frames(item.__traceback__, repo_dir)},
        })
    primary = values[-1]
    ts = timestamp or datetime.now(timezone.utc)
    tags = {"environment": environment, "release": release, "server_name": "web-1"}
    tags.update(extra_tags or {})
    return {
        "event_id": uuid.uuid4().hex,
        "project": project,
        "title": f"{primary['type']}: {primary['value']}" if primary["value"] else primary["type"],
        "level": "error",
        "platform": "python",
        "timestamp": ts.isoformat().replace("+00:00", "Z"),
        "release": release,
        "environment": environment,
        "exception": {"values": values},
        "tags": tags,
        "contexts": {"runtime": {"name": "CPython", "version": sys.version.split()[0]},
                     "os": {"name": os.uname().sysname if hasattr(os, "uname") else "unknown"}},
    }


def build_bug_events(
    bug: SeededBug,
    manifest: Manifest,
    project_root: Path,
    *,
    occurrences: int | None = None,
    window: timedelta = timedelta(hours=23),
    rng: random.Random | None = None,
    now: datetime | None = None,
) -> list[dict]:
    """Trigger ``bug`` once per occurrence and return the resulting events.

    Raises RuntimeError if the trigger does not raise the expected exception,
    which means the target repo no longer reproduces the bug.
    """
    rng = rng or random.Random()
    now = now or datetime.now(timezone.utc)
    repo_dir = manifest.repo_dir(project_root, bug.project)
    count = occurrences if occurrences is not None else bug.occurrences
    events = []
    for _ in range(count):
        exc = run_trigger(repo_dir, bug.module, bug.function, bug.args)
        if exc is None:
            raise RuntimeError(f"{bug.id}: {bug.module}.{bug.function} did not raise")
        if type(exc).__name__ != bug.expect:
            raise RuntimeError(f"{bug.id}: expected {bug.expect}, got {type(exc).__name__}: {exc}")
        ts = now - timedelta(seconds=rng.uniform(0, window.total_seconds()))
        events.append(event_from_exception(
            exc, repo_dir, project=bug.project, release=manifest.release(bug.project),
            timestamp=ts,
        ))
    return events
