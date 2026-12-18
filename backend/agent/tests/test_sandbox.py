"""Sandbox isolation and verification semantics. Docker tests skip without Docker."""
import textwrap

import pytest

from agent.core.redact import redact
from agent.repos.local_remotes import publish_local_remote
from agent.repos.patches import diff_stats, make_unified_diff
from agent.repos.workspace import RepoSpec, RepoWorkspace
from agent.sandbox.junit import parse_junit
from agent.sandbox.models import SandboxJob
from agent.sandbox.runner import UnsafePath, _safe_relpath

# ------------------------------------------------------------------ unit (no docker)


def test_junit_parsing():
    xml = """<testsuites><testsuite name="pytest" errors="1" failures="1">
      <testcase classname="tests.test_a" name="test_ok"/>
      <testcase classname="tests.test_a" name="test_bad"><failure message="x"/></testcase>
      <testcase classname="tests.test_b.TestK" name="test_m"><skipped/></testcase>
      <testcase classname="tests.test_b" name="test_err"><error message="e"/></testcase>
    </testsuite></testsuites>"""
    r = parse_junit(xml)
    assert (r.total, r.passed, r.failed, r.errors, r.skipped) == (4, 1, 1, 1, 1)
    assert r.failed_tests == ["tests/test_a.py::test_bad", "tests/test_b.py::test_err"]


def test_redaction():
    text = ("token ghp_" + "a" * 36 + " key sk-ant-api03-" + "b" * 30
            + " Authorization: Bearer abc.def password=hunter2secret postgresql://u:pw@h/db")
    out = redact(text)
    for secret in ("ghp_a", "sk-ant-api03-b", "abc.def", "hunter2secret", ":pw@"):
        assert secret not in out
    assert "postgresql://u:***@h/db" in out


def test_diff_helpers():
    patch = make_unified_diff("pkg/m.py", "a = 1\nb = 2\n", "a = 1\nb = 3\nc = 4\n")
    assert patch.startswith("--- a/pkg/m.py\n+++ b/pkg/m.py\n")
    stats = diff_stats(patch)
    assert (stats.files, stats.added, stats.removed, stats.changed) == (["pkg/m.py"], 2, 1, 3)


@pytest.mark.parametrize("bad", ["../evil.py", "/etc/passwd", "tests/../../x.py", ""])
def test_unsafe_test_paths_rejected(bad):
    with pytest.raises(UnsafePath):
        _safe_relpath(bad)


# ------------------------------------------------------------------- docker tests

def _docker():
    from agent.sandbox.runner import DockerSandbox, SandboxUnavailable

    try:
        return DockerSandbox()
    except SandboxUnavailable as exc:
        pytest.skip(str(exc))


CALC = textwrap.dedent('''\
    def ratio(a, b):
        return a / b


    def double(x):
        return x * 2
''')
CALC_TESTS = textwrap.dedent('''\
    from calc.core import double, ratio


    def test_ratio():
        assert ratio(6, 3) == 2


    def test_double():
        assert double(2) == 4
''')
REPRO = "from calc.core import ratio\n\n\ndef test_zero():\n    assert ratio(1, 0) == 0\n"


@pytest.fixture(scope="module")
def sandbox():
    return _docker()


@pytest.fixture()
def checkout(tmp_path):
    def make(extra_tests: str = ""):
        src = tmp_path / "src"
        (src / "calc").mkdir(parents=True)
        (src / "tests").mkdir()
        (src / "calc" / "__init__.py").write_text("")
        (src / "calc" / "core.py").write_text(CALC)
        (src / "tests" / "test_core.py").write_text(CALC_TESTS + extra_tests)
        (src / "pyproject.toml").write_text('[tool.pytest.ini_options]\npythonpath = ["."]\n')
        bare = publish_local_remote(src, tmp_path / "remotes", "calc")
        spec = RepoSpec(project="calc-test", github_repo="o/calc", clone_url=str(bare))
        return RepoWorkspace(root=tmp_path / "repos", token="").ensure(spec)
    return make


def _fix_patch(co):
    src = (co.path / "calc/core.py").read_text()
    return make_unified_diff("calc/core.py", src, src.replace("    return a / b", "    return a / b if b else 0"))


def test_known_good_and_regression_patches(sandbox, checkout, tmp_path):
    from agent.sandbox.verification import Verifier

    co = checkout()
    verifier = Verifier(sandbox, baseline_dir=tmp_path / "baselines")
    assert not verifier.run_new_test(co, "tests/test_repro.py", REPRO).passed      # reproduces

    good = verifier.verify(co, _fix_patch(co), "tests/test_repro.py", REPRO)
    assert good.both_pass and good.suite_passed_count == 3

    src = (co.path / "calc/core.py").read_text()
    regression = make_unified_diff("calc/core.py", src, src.replace("    return a / b", "    return 0"))
    bad = verifier.verify(co, regression, "tests/test_repro.py", REPRO)
    assert bad.new_test == "pass" and bad.suite == "fail"
    assert bad.new_failures == ["tests/test_core.py::test_ratio"]
    assert "test_ratio" in bad.logs


def test_red_baseline_is_tolerated_but_new_failures_are_not(sandbox, checkout, tmp_path):
    from agent.sandbox.verification import Verifier

    co = checkout(extra_tests="\n\ndef test_already_broken():\n    assert False\n")
    verifier = Verifier(sandbox, baseline_dir=tmp_path / "baselines")
    base = verifier.baseline(co)
    assert base.red and base.failed_tests == ["tests/test_core.py::test_already_broken"]

    outcome = verifier.verify(co, _fix_patch(co), "tests/test_repro.py", REPRO)
    assert outcome.both_pass and outcome.baseline_red


def test_host_checkout_never_modified(sandbox, checkout):
    co = checkout()
    before = (co.path / "calc/core.py").read_text()
    result = sandbox.run(SandboxJob(co.path, "python -m pytest -q", patch=_fix_patch(co),
                                    files={"tests/test_repro.py": REPRO}),
                         sandbox.ensure_image(co.spec.project, co.path))
    assert result.passed
    assert (co.path / "calc/core.py").read_text() == before
    assert not (co.path / "tests" / "test_repro.py").exists()


def test_patch_that_does_not_apply(sandbox, checkout):
    co = checkout()
    patch = make_unified_diff("calc/core.py", "something else\n", "entirely\n")
    result = sandbox.run(SandboxJob(co.path, "python -m pytest -q", patch=patch),
                         sandbox.ensure_image(co.spec.project, co.path))
    assert not result.patch_applied and result.summary() == "patch did not apply"


def test_isolation_no_network_not_root_readonly_rootfs(sandbox, checkout):
    co = checkout()
    probe = textwrap.dedent('''\
        import os, socket, pytest


        def test_no_network():
            with pytest.raises(OSError):
                socket.create_connection(("1.1.1.1", 53), timeout=2)


        def test_not_root():
            assert os.getuid() == 1000


        def test_root_fs_read_only():
            with pytest.raises(OSError):
                open("/usr/evil", "w")


        def test_source_mount_read_only():
            with pytest.raises(OSError):
                open("/src/calc/core.py", "a")
    ''')
    result = sandbox.run(SandboxJob(co.path, "python -m pytest -q", files={"tests/test_probe.py": probe},
                                    test_selector=["tests/test_probe.py"]),
                         sandbox.ensure_image(co.spec.project, co.path))
    assert result.passed, result.output
    assert result.report.passed == 4


def test_timeout_kills_container(sandbox, checkout):
    co = checkout()
    slow = "import time\n\n\ndef test_slow():\n    time.sleep(60)\n"
    result = sandbox.run(SandboxJob(co.path, "python -m pytest -q", files={"tests/test_slow.py": slow},
                                    test_selector=["tests/test_slow.py"], timeout_s=3),
                         sandbox.ensure_image(co.spec.project, co.path))
    assert result.timed_out and not result.passed and result.duration_s < 30
