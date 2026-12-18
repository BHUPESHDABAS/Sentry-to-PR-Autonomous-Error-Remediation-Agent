"""Phase 3 exit check: the sandbox tells known-good patches from known-bad ones.

For every seeded bug:
  1. reproducing test on unpatched code      -> must FAIL
  2. known-good patch: new test + suite      -> both PASS
  3. known-bad (no-op) patch                 -> new test FAILS

    python -m scripts.check_sandbox [--only ORD-1 ...] [--workers 4]
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agent.core.config import get_settings
from agent.repos.local_remotes import publish_local_remote
from agent.repos.workspace import RepoSpec, RepoWorkspace
from agent.sandbox.runner import DockerSandbox
from agent.sandbox.seeded import good_patch, load_seeded_bugs, noop_patch, reproducing_test
from agent.sandbox.verification import Verifier

REPO_MAP = Path(__file__).resolve().parents[1] / "config" / "repo_map.json"


def checkouts():
    settings = get_settings()
    ws = RepoWorkspace(token="")
    out = {}
    for entry in json.loads(REPO_MAP.read_text())["projects"]:
        bare = publish_local_remote(settings.project_root / entry["source_dir"], settings.local_remotes_dir,
                                    entry["project"], entry["default_branch"])
        spec = RepoSpec(project=entry["project"], github_repo=entry["github_repo"],
                        default_branch=entry["default_branch"], test_command=entry["test_command"],
                        clone_url=str(bare))
        out[entry["project"]] = ws.ensure(spec)
    return out


def check(bug, checkout, verifier):
    test_code = reproducing_test(bug)
    repro = verifier.run_new_test(checkout, bug.test_path, test_code)
    good = verifier.verify(checkout, good_patch(bug, checkout.path), bug.test_path, test_code)
    bad = verifier.verify(checkout, noop_patch(bug, checkout.path), bug.test_path, test_code)
    ok = (not repro.passed and good.both_pass and bad.new_test == "fail")
    return bug, repro, good, bad, ok


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", action="append")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)

    bugs = [b for b in load_seeded_bugs() if not args.only or b.id in args.only]
    repos = checkouts()
    verifier = Verifier(DockerSandbox())
    started = time.monotonic()
    for checkout in repos.values():            # build images + baselines up front
        base = verifier.baseline(checkout)
        print(f"baseline {checkout.spec.project:16} {base.total} tests, "
              f"{'RED: ' + ', '.join(base.failed_tests) if base.red else 'green'}")

    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(lambda b: check(b, repos[b.project], verifier), bugs))

    print(f"\n{'bug':8} {'unpatched':10} {'good: new/suite':16} {'bad: new/suite':16} result")
    passed = 0
    for bug, repro, good, bad, ok in results:
        passed += ok
        print(f"{bug.id:8} {repro.status:10} {good.new_test + '/' + good.suite:16} "
              f"{bad.new_test + '/' + bad.suite:16} {'OK' if ok else 'MISMATCH'}")
        if not ok:
            print("   ", good.logs[:500] or bad.logs[:500] or repro.output[-500:])
    print(f"\n{passed}/{len(results)} bugs behave as expected "
          f"({time.monotonic() - started:.0f}s, {len(results) * 5} sandbox runs)")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
