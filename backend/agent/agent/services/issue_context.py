"""Everything the agent needs about one issue: event, repo, checkout, code."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from agent.clients.sentry_client import SentryClient, SentryEvent, SentryIssue
from agent.repos.code_context import CodeChunk, build_code_context
from agent.repos.workspace import Checkout, RepoSpec, RepoWorkspace
from agent.services.repo_map import get_repo_spec


@dataclass(frozen=True)
class IssueContext:
    issue: SentryIssue
    event: SentryEvent
    repo: RepoSpec
    checkout: Checkout
    chunks: list[CodeChunk]


def load_issue_context(issue_id: str, *, sentry: SentryClient, workspace: RepoWorkspace,
                       db: Session) -> IssueContext:
    issue = sentry.get_issue(issue_id)
    event = sentry.latest_event(issue_id)
    spec = get_repo_spec(db, issue.project)
    checkout = workspace.ensure(spec)
    return IssueContext(issue=issue, event=event, repo=spec, checkout=checkout,
                        chunks=build_code_context(checkout.path, event))
