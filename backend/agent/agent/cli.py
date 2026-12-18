"""Operator CLI.

    python -m agent.cli init-db
    python -m agent.cli seed-repo-map [--local] [--force]
    python -m agent.cli inspect <issue_id> [--json]
"""
from __future__ import annotations

import argparse
import json
import sys

from agent.clients.sentry_client import SentryClient
from agent.core import database
from agent.repos.workspace import RepoWorkspace
from agent.services.issue_context import IssueContext, load_issue_context
from agent.services.repo_map import seed_repo_map


def _print_context(ctx: IssueContext) -> None:
    issue, event, repo = ctx.issue, ctx.event, ctx.repo
    print(f"Issue    {issue.id} ({issue.short_id})  {issue.title}")
    print(f"         {issue.count} events · first seen {issue.first_seen} · last seen {issue.last_seen}")
    print(f"Project  {issue.project}")
    print(f"Repo     {repo.github_repo}  branch={repo.default_branch}  lang={repo.language}")
    print(f"         clone={repo.remote_url}")
    print(f"         checkout={ctx.checkout.path} @ {ctx.checkout.head_sha[:10]}")
    print(f"         test_command={repo.test_command!r}")
    print("\nStack trace (most recent call last):")
    for exc in event.exceptions:
        for f in exc.frames:
            marker = "app" if f.in_app else "   "
            print(f"  [{marker}] {f.filename}:{f.lineno} in {f.function}")
            if f.context_line:
                print(f"          {f.context_line.strip()}")
        print(f"  {exc.type}: {exc.value}")
    print(f"\nCode context ({len(ctx.chunks)} chunks):")
    for chunk in ctx.chunks:
        print("\n" + chunk.render())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db", help="create agent tables")
    seed = sub.add_parser("seed-repo-map", help="seed project_repo_map from config/repo_map.json")
    seed.add_argument("--local", action="store_true", help="clone from local bare repos built from target_repos/")
    seed.add_argument("--force", action="store_true", help="rebuild local bare repos")
    inspect = sub.add_parser("inspect", help="print repo, stack frames and code context for an issue")
    inspect.add_argument("issue_id")
    inspect.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    database.init_db()
    if args.cmd == "init-db":
        print("agent tables ready")
    elif args.cmd == "seed-repo-map":
        with database.session_scope() as db:
            for row in seed_repo_map(db, local=args.local, force_remotes=args.force):
                print(f"{row.project:16} -> {row.github_repo}  clone={row.clone_url or 'github'}")
    elif args.cmd == "inspect":
        with SentryClient() as sentry, database.session_scope() as db:
            ctx = load_issue_context(args.issue_id, sentry=sentry, workspace=RepoWorkspace(), db=db)
        if args.json:
            json.dump({"issue": ctx.issue.to_dict(), "event": ctx.event.to_dict(),
                       "repo": ctx.repo.__dict__, "head_sha": ctx.checkout.head_sha,
                       "chunks": [c.to_dict() for c in ctx.chunks]}, sys.stdout, indent=2)
            print()
        else:
            _print_context(ctx)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
