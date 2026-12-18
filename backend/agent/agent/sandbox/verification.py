"""Spec section 8: the two verification commands plus the suite baseline.

1. the new reproducing test alone  -> must pass
2. full suite + new test           -> no new failures vs the baseline
   (baseline = suite on the unpatched default branch, recorded once per
   commit; a red baseline is tolerated but flagged)
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from agent.core.config import get_settings
from agent.repos.workspace import Checkout
from agent.sandbox.models import SandboxJob, SandboxResult
from agent.sandbox.runner import DockerSandbox

# pytest exit codes: 0 ok, 1 tests failed, 2 interrupted, 3 internal, 4 usage, 5 no tests
_PYTEST_RAN = {0, 1}


@dataclass(frozen=True)
class Baseline:
    project: str
    head_sha: str
    failed_tests: list[str]
    total: int
    ok: bool                       # baseline ran at all (collected tests)

    @property
    def red(self) -> bool:
        return bool(self.failed_tests)


@dataclass(frozen=True)
class VerifyOutcome:
    new_test: str                  # pass | fail
    suite: str                     # pass | fail
    new_failures: list[str]
    baseline_red: bool
    new_test_summary: str
    suite_summary: str
    suite_passed_count: int
    logs: str = field(repr=False)

    @property
    def both_pass(self) -> bool:
        return self.new_test == "pass" and self.suite == "pass"

    def failed_checks(self) -> list[str]:
        return [name for name, r in (("new_test", self.new_test), ("suite", self.suite)) if r != "pass"]

    def to_dict(self) -> dict:
        return asdict(self)


class Verifier:
    def __init__(self, sandbox: DockerSandbox, baseline_dir: Path | None = None) -> None:
        self.sandbox = sandbox
        self.baseline_dir = baseline_dir or get_settings().workdir / "baselines"

    def image_for(self, checkout: Checkout) -> str:
        return self.sandbox.ensure_image(checkout.spec.project, checkout.path, checkout.spec.language)

    def _job(self, checkout: Checkout, *, patch: str = "", files: dict[str, str] | None = None,
             selector: list[str] | None = None) -> SandboxJob:
        return SandboxJob(repo_path=checkout.path, command=checkout.spec.test_command,
                          patch=patch, files=files or {}, test_selector=selector or [])

    # ------------------------------------------------------------- baseline

    def baseline(self, checkout: Checkout) -> Baseline:
        path = self.baseline_dir / f"{checkout.spec.project}-{checkout.head_sha}.json"
        if path.is_file():
            return Baseline(**json.loads(path.read_text()))
        result = self.sandbox.run(self._job(checkout), self.image_for(checkout))
        report = result.report
        baseline = Baseline(
            project=checkout.spec.project, head_sha=checkout.head_sha,
            failed_tests=report.failed_tests if report else [],
            total=report.total if report else 0,
            ok=report is not None and result.exit_code in _PYTEST_RAN,
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(baseline), indent=2))
        return baseline

    # ---------------------------------------------------------------- checks

    def run_new_test(self, checkout: Checkout, test_path: str, test_code: str, *, patch: str = "",
                     selector: list[str] | None = None) -> SandboxResult:
        """Run only the reproducing test (on unpatched code when patch is empty)."""
        return self.sandbox.run(
            self._job(checkout, patch=patch, files={test_path: test_code}, selector=selector or [test_path]),
            self.image_for(checkout),
        )

    def run_suite(self, checkout: Checkout, *, patch: str, files: dict[str, str]) -> SandboxResult:
        return self.sandbox.run(self._job(checkout, patch=patch, files=files), self.image_for(checkout))

    def verify(self, checkout: Checkout, patch: str, test_path: str, test_code: str,
               selector: list[str] | None = None) -> VerifyOutcome:
        baseline = self.baseline(checkout)
        new = self.run_new_test(checkout, test_path, test_code, patch=patch, selector=selector)
        suite = self.run_suite(checkout, patch=patch, files={test_path: test_code})

        new_failures: list[str] = []
        if suite.report is not None:
            new_failures = sorted(set(suite.report.failed_tests) - set(baseline.failed_tests))
        suite_ok = (
            suite.patch_applied and not suite.timed_out and suite.report is not None
            and suite.exit_code in _PYTEST_RAN and not new_failures
            and (baseline.red or suite.exit_code == 0)
        )
        logs = []
        if not new.passed:
            logs.append(f"== new test ({new.summary()}) ==\n{new.output}")
        if not suite_ok:
            extra = f"; new failures: {', '.join(new_failures)}" if new_failures else ""
            logs.append(f"== suite ({suite.summary()}{extra}) ==\n{suite.output}")
        return VerifyOutcome(
            new_test=new.status, suite="pass" if suite_ok else "fail",
            new_failures=new_failures, baseline_red=baseline.red,
            new_test_summary=new.summary(), suite_summary=suite.summary(),
            suite_passed_count=suite.report.passed if suite.report else 0,
            logs="\n\n".join(logs),
        )
