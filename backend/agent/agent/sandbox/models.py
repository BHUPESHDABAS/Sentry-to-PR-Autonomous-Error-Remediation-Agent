from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

DEFAULT_TIMEOUT_S = 300
MAX_LOG_CHARS = 6000

# Exit codes the in-container script uses for its own failures.
EXIT_PATCH_FAILED = 90
EXIT_SETUP_FAILED = 91


@dataclass(frozen=True)
class SandboxJob:
    repo_path: Path                      # host checkout, mounted read-only
    command: str                         # e.g. "python -m pytest -q"
    patch: str = ""                      # unified diff applied inside the container
    files: dict[str, str] = field(default_factory=dict)   # extra files to write (new test)
    test_selector: list[str] = field(default_factory=list)  # pytest node ids / paths
    timeout_s: int = DEFAULT_TIMEOUT_S


@dataclass(frozen=True)
class TestReport:
    total: int = 0
    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0
    failed_tests: list[str] = field(default_factory=list)  # "path::name" node ids

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class SandboxResult:
    exit_code: int
    timed_out: bool
    duration_s: float
    output: str                       # truncated combined stdout/stderr
    report: TestReport | None
    image: str

    @property
    def patch_applied(self) -> bool:
        return self.exit_code != EXIT_PATCH_FAILED

    @property
    def setup_ok(self) -> bool:
        return self.exit_code != EXIT_SETUP_FAILED

    @property
    def passed(self) -> bool:
        return self.exit_code == 0 and not self.timed_out

    @property
    def status(self) -> str:
        return "pass" if self.passed else "fail"

    def summary(self) -> str:
        if self.timed_out:
            return "timed out"
        if not self.patch_applied:
            return "patch did not apply"
        if not self.setup_ok:
            return "sandbox setup failed"
        r = self.report
        if r is None:
            return f"exit {self.exit_code}, no junit report"
        return (f"{r.passed} passed, {r.failed} failed, {r.errors} errors, {r.skipped} skipped"
                f" (exit {self.exit_code})")

    def to_dict(self) -> dict:
        data = asdict(self)
        data.update(status=self.status, patch_applied=self.patch_applied, summary=self.summary())
        return data
