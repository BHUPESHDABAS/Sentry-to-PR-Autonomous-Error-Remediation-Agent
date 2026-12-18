"""Trigger every seeded bug in target_repos/ and post the real tracebacks to
the (mock) Sentry ingest endpoint, the way an SDK would.

    python -m scripts.seed_errors                 # all bugs + noise
    python -m scripts.seed_errors --only ORD-1    # one bug
    python -m scripts.seed_errors --reset         # wipe the mock first
"""
from __future__ import annotations

import argparse
import os
import random
import sys
from pathlib import Path

import httpx

from app.core.config import get_settings
from app.services.seeding import build_bug_events, load_manifest


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default=os.getenv("SENTRY_BASE_URL", "http://localhost:8000"))
    parser.add_argument("--token", default=os.getenv("SENTRY_AUTH_TOKEN", ""))
    parser.add_argument("--manifest", type=Path, default=settings.manifest_path)
    parser.add_argument("--project-root", type=Path, default=settings.project_root)
    parser.add_argument("--only", action="append", help="bug id(s) to seed")
    parser.add_argument("--no-noise", action="store_true", help="skip infrastructure noise errors")
    parser.add_argument("--occurrences", type=int, help="override events per bug")
    parser.add_argument("--reset", action="store_true", help="delete all mock data first")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed for event timestamps")
    args = parser.parse_args(argv)

    manifest = load_manifest(args.manifest)
    bugs = [b for b in manifest.bugs
            if (not args.only or b.id in args.only) and not (args.no_noise and b.is_noise)]
    if args.only and len(bugs) != len(set(args.only)):
        known = {b.id for b in manifest.bugs}
        print(f"unknown bug id(s): {sorted(set(args.only) - known)}", file=sys.stderr)
        return 2

    headers = {"Authorization": f"Bearer {args.token}"} if args.token else {}
    rng = random.Random(args.seed)
    with httpx.Client(base_url=args.base_url, headers=headers, timeout=10) as client:
        if args.reset:
            client.post("/api/mock/reset").raise_for_status()
            print("mock sentry reset")
        total = 0
        for bug in bugs:
            events = build_bug_events(bug, manifest, args.project_root,
                                      occurrences=args.occurrences, rng=rng)
            issue_id = None
            for event in events:
                resp = client.post(f"/api/0/projects/{manifest.org}/{bug.project}/events/", json=event)
                resp.raise_for_status()
                issue_id = resp.json()["issue_id"]
            total += len(events)
            frame = events[0]["exception"]["values"][-1]["stacktrace"]["frames"][-1]
            print(f"{bug.id:8} {bug.project:16} issue={issue_id:>3} events={len(events):>2}  "
                  f"{events[0]['title'][:60]}  @ {frame['filename']}:{frame['lineno']}")
    print(f"posted {total} events for {len(bugs)} bugs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
