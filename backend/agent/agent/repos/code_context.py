"""Code context for an error, read straight from the stack trace (no RAG).

For every in-app frame (innermost first) we take the enclosing function or
method from the checked-out source, plus the module header (imports and
top-level constants, which bugs often depend on) and the module's existing
test file so generated tests follow project conventions.
"""
from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path

from agent.clients.sentry_client import Frame, SentryEvent

MAX_FRAMES = 5
MAX_TEST_FILE_LINES = 200

_FUNC_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
_SCOPE_NODES = (*_FUNC_NODES, ast.ClassDef)


@dataclass(frozen=True)
class CodeChunk:
    kind: str          # "function" | "module_header" | "test_file"
    path: str          # repo-relative
    symbol: str        # qualified name, "<module>" or "<tests>"
    start_line: int
    end_line: int
    code: str          # source with line numbers
    reason: str        # why it was included

    def to_dict(self) -> dict:
        return asdict(self)

    def render(self) -> str:
        return f"# {self.path} :: {self.symbol} (lines {self.start_line}-{self.end_line}) [{self.reason}]\n{self.code}"


def number_lines(lines: list[str], start: int) -> str:
    return "\n".join(f"{start + i:>4} | {line}" for i, line in enumerate(lines))


def _scopes(tree: ast.AST, prefix: str = "") -> list[tuple[str, ast.AST]]:
    """All functions/classes with qualified names, outermost first."""
    out = []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, _SCOPE_NODES):
            name = f"{prefix}{node.name}"
            out.append((name, node))
            out.extend(_scopes(node, name + "."))
    return out


def _node_start(node: ast.AST) -> int:
    decorators = getattr(node, "decorator_list", [])
    return min([node.lineno, *(d.lineno for d in decorators)])  # type: ignore[attr-defined]


def find_symbol(tree: ast.AST, lineno: int | None, function: str | None) -> tuple[str, ast.AST] | None:
    """Innermost function containing ``lineno``; falls back to a name match
    when the line moved (the event came from an older release)."""
    scopes = _scopes(tree)
    if lineno is not None:
        containing = [(n, s) for n, s in scopes
                      if isinstance(s, _FUNC_NODES) and _node_start(s) <= lineno <= s.end_lineno]  # type: ignore[attr-defined]
        if containing:
            name, node = max(containing, key=lambda item: _node_start(item[1]))
            if function is None or node.name == function:  # type: ignore[attr-defined]
                return name, node
    if function:
        for name, node in scopes:
            if isinstance(node, _FUNC_NODES) and node.name == function:
                return name, node
    return None


def module_header(tree: ast.Module, lines: list[str]) -> tuple[int, int, list[str]] | None:
    """Docstring, imports and top-level assignments, in source order."""
    picked: list[int] = []
    for index, node in enumerate(tree.body):
        is_docstring = (index == 0 and isinstance(node, ast.Expr)
                        and isinstance(getattr(node, "value", None), ast.Constant)
                        and isinstance(node.value.value, str))
        if is_docstring or isinstance(node, (ast.Import, ast.ImportFrom, ast.Assign, ast.AnnAssign)):
            picked.extend(range(node.lineno, node.end_lineno + 1))  # type: ignore[attr-defined]
    if not picked:
        return None
    selected = sorted(set(picked))
    first, last = selected[0], selected[-1]
    out, prev = [], None
    for n in selected:
        if prev is not None and n != prev + 1:
            out.append("     ...")
        out.append(f"{n:>4} | {lines[n - 1]}")
        prev = n
    return first, last, out


def find_test_file(repo: Path, source_path: str) -> Path | None:
    stem = Path(source_path).stem
    candidates = sorted(repo.rglob(f"test_{stem}.py")) + sorted(repo.rglob(f"{stem}_test.py"))
    candidates = [c for c in candidates if ".git" not in c.parts]
    return candidates[0] if candidates else None


def innermost_app_frames(event: SentryEvent, limit: int = MAX_FRAMES) -> list[Frame]:
    frames: list[Frame] = []
    for exc in reversed(event.exceptions):
        frames.extend(reversed(exc.app_frames()))
    unique, seen = [], set()
    for frame in frames:
        key = (frame.filename, frame.function)
        if key not in seen:
            seen.add(key)
            unique.append(frame)
    return unique[:limit]


def build_code_context(repo: Path, event: SentryEvent, max_frames: int = MAX_FRAMES) -> list[CodeChunk]:
    chunks: list[CodeChunk] = []
    headers_done: set[str] = set()
    tests_done: set[str] = set()

    for depth, frame in enumerate(innermost_app_frames(event, max_frames)):
        path = repo / frame.filename
        if not path.is_file() or path.suffix != ".py":
            continue
        source = path.read_text()
        lines = source.splitlines()
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue

        found = find_symbol(tree, frame.lineno, frame.function)
        reason = "raising frame" if depth == 0 else f"caller (depth {depth})"
        if found:
            name, node = found
            start, end = _node_start(node), node.end_lineno  # type: ignore[attr-defined]
            chunks.append(CodeChunk("function", frame.filename, name, start, end,
                                    number_lines(lines[start - 1:end], start), reason))
        elif frame.lineno:
            start = max(1, frame.lineno - 10)
            end = min(len(lines), frame.lineno + 10)
            chunks.append(CodeChunk("function", frame.filename, frame.function or "<module>",
                                    start, end, number_lines(lines[start - 1:end], start),
                                    reason + ", symbol not found"))

        if frame.filename not in headers_done:
            headers_done.add(frame.filename)
            header = module_header(tree, lines)
            if header:
                first, last, rendered = header
                chunks.append(CodeChunk("module_header", frame.filename, "<module>", first, last,
                                        "\n".join(rendered), "imports and module constants"))

        if frame.filename not in tests_done:
            tests_done.add(frame.filename)
            test_path = find_test_file(repo, frame.filename)
            if test_path:
                test_lines = test_path.read_text().splitlines()[:MAX_TEST_FILE_LINES]
                chunks.append(CodeChunk("test_file", test_path.relative_to(repo).as_posix(), "<tests>",
                                        1, len(test_lines), number_lines(test_lines, 1),
                                        f"existing tests for {frame.filename}"))
    return chunks
