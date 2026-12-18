# Sentry-to-PR: Autonomous Error Remediation Agent

A scheduled multi-agent system (LangGraph) that pulls new errors from an
error-tracking API, writes a reproducing test, has Claude generate a fix,
verifies it in a Docker sandbox, and opens a GitHub PR only when the new test
and the existing suite both pass. It never auto-merges.

The error tracker is a **mock Sentry** with the same API contract as
sentry.io, so switching to real Sentry is a config change (`SENTRY_BASE_URL`,
`SENTRY_AUTH_TOKEN`).

## Architecture

```
   frontend/ (React, :5173)                      backend/mock_sentry (FastAPI, :8000)
 ┌───────────────────────────┐   REST    ┌──────────────────────────────────────────┐
 │ Issues · Issue detail     │ ────────► │ /api/0/...  Sentry-shaped API            │
 │ Post error:               │           │ /api/mock/... seeded bugs, reset         │
 │   - fire seeded bug       │           └───────────────┬──────────────────────────┘
 │   - custom event / JSON   │                           │ SQLAlchemy
 └───────────────────────────┘                   ┌───────▼────────┐
                                                 │   PostgreSQL   │  mock_sentry, agent DBs
 scripts/seed_errors.py ── real tracebacks ────► └───────▲────────┘
   (runs target_repos/ bugs)                             │
                                         backend/agent (LangGraph, later phases)
                         triage → locate → write_test → confirm_fails → fix ⇄ verify → open_pr
```

## Repository layout

```
backend/
  mock_sentry/
    app/
      core/        config, database
      models/      Project, Issue, Event, StackFrame
      schemas/     ingest + update payloads (Pydantic)
      services/    grouping (fingerprints), ingest, serializers (Sentry wire format), seeding
      api/routes/  projects, issues, events, mock_admin
    scripts/seed_errors.py
    tests/
  agent/
    agent/
      core/        config (.env aware), database
      models/      project_repo_map, runs, issue_runs, attempts
      clients/     sentry_client (real Sentry or mock)
      repos/       git wrapper, workspace (clone/reset), local bare remotes, code_context (AST), patches
      sandbox/     Docker runner, per-repo images, junit parsing, baseline + verification
      services/    repo_map, issue_context
      cli.py       init-db · seed-repo-map · inspect
    config/repo_map.json
    scripts/check_sandbox.py
    tests/
frontend/          React + Vite + TS
  src/api/         typed API client
  src/components/  shared UI
  src/features/sentry/   issues list, issue detail, post-error page
target_repos/      3 sample services with 15 seeded bugs and their own test suites
eval/seeded_bugs.json   bug manifest: trigger inputs, expected exception, known-good fix
infra/postgres/    init script (one DB per service)
```

## Running

Backend and frontend run independently.

```bash
make install          # python venv + npm install

# Option A: everything in Docker
docker compose up -d --build          # postgres :5432, mock-sentry :8000, frontend :5173

# Option B: local dev
make db               # postgres only
make backend          # mock Sentry API on :8000 (hot reload)
make frontend         # UI on :5173 (hot reload)

make seed             # trigger all seeded bugs, post real tracebacks
make repo-map         # seed project_repo_map (local bare git remotes from target_repos/)
make inspect ISSUE=13 # repo + stack frames + code context for an issue
make sandbox-check    # known-good vs known-bad patches in the Docker sandbox
make test             # backend tests + target-repo suites
```

Quick check:

```bash
curl "localhost:8000/api/0/projects/acme/orders-service/issues/?statsPeriod=24h&query=is:unresolved"
curl  localhost:8000/api/0/issues/1/events/latest/
```

## Mock Sentry API

| Endpoint | Purpose |
|---|---|
| `GET /api/0/projects/{org}/{project}/issues/?statsPeriod=24h&query=is:unresolved&sort=freq` | List issues (cursor pagination via `Link`) |
| `GET /api/0/issues/{id}/` | Issue detail |
| `GET /api/0/issues/{id}/events/latest/` | Latest event with full stack trace |
| `GET /api/0/issues/{id}/events/` | Event list |
| `PUT /api/0/issues/{id}/` | `{"status": "resolved", "statusDetails": {...}}` |
| `POST /api/0/projects/{org}/{project}/events/` | Ingest an event (SDK payload shape) |
| `GET /api/0/organizations/{org}/projects/` · `/issues/` | Org-wide listing (UI) |
| `GET /api/mock/seeded-bugs` · `POST /api/mock/seeded-bugs/{id}/fire` · `POST /api/mock/seed-all` · `POST /api/mock/reset` | Mock-only helpers |

Responses use real Sentry field names (`shortId`, `culprit`, `count`,
`entries[].data.values[].stacktrace.frames[]` with `lineNo`/`inApp`/`context`,
tags as a list). Events also include the spec's flat fields (`issue_id`,
`project`, `exception.values[].stacktrace.frames[]` with `lineno`/`context_line`).
Events are grouped by exception type plus the innermost in-app frame. A new event
on a resolved issue reopens it as a regression.

## Seeded bugs

No stack trace is fabricated. The seeder imports each sample app, calls the
buggy function with inputs that hit the bug, and converts the real exception
the way the Sentry SDK does: frames, line numbers, source context, locals, and
in-app flags.

| Repo | Bugs |
|---|---|
| orders-service | division by zero, wrong type, off-by-one, bad date parsing, None handling |
| billing-service | missing key, wrong condition, wrong type, off-by-one, None handling |
| auth-service | bad date parsing, missing key, wrong condition, None handling, division by zero |

Plus 2 infrastructure noise errors (connection refused) for triage to drop.
Every bug has a known-good fix in `eval/seeded_bugs.json`. The test suite
checks that each fix stops the exception and keeps the repo's existing suite green.

## Build phases

| # | Phase | Exit check | Status |
|---|---|---|---|
| 1 | Mock Sentry API + Postgres + seeder + 3 target repos (15 bugs) + UI | `curl` issues endpoint shows real traces for all 15 | ✅ |
| 2 | Sentry client, project→repo map, repo clone, stack-frame code context | Given an issue, prints repo + stack frames | ✅ buggy function is the first context chunk for 15/15 |
| 3 | Docker sandbox runner | Known-good patch passes, known-bad fails | ✅ 15/15 (75 sandbox runs) |
| 4 | Nodes: locate, write_test, confirm_test_fails | Valid failing test for ≥ 80% of bugs | |
| 5 | Nodes: fix, verify + LangGraph wiring + retry edge | End-to-end on one bug locally | |
| 6 | Postgres checkpointer | Kill mid-run, resume from checkpoint | |
| 7 | GitHub PR node + dedupe + guards | PR opens with correct body; never on failure | |
| 8 | Triage + scheduler + cost cap | Daily run handles 5 issues unattended | |
| 9 | Agent dashboard + Langfuse tracing | Demo-able in 2 minutes | |
| 10 | Evaluation run | Results table filled with measured numbers | |

## Sandbox

Every test run happens in a throwaway container (`agent/sandbox/runner.py`):

- **Image per repo**: Python 3.11 plus the repo's `requirements.txt`, tagged by a
  hash of its dependencies. Building is the only step with network access.
- **Host never modified**: the checkout is mounted read-only at `/src` and copied
  into a tmpfs. The patch (`git apply`) and the new test file are applied to that copy.
- **Limits**: `--network none`, 1 CPU, 1 GB RAM (no swap), 256 PIDs, read-only
  root filesystem, all capabilities dropped, `no-new-privileges`, uid 1000, and a
  5-minute timeout after which the container is killed.
- **Outputs**: exit code, parsed junit XML (failing test IDs), and stdout/stderr,
  truncated and with secrets redacted.

Verification (`agent/sandbox/verification.py`) runs two commands: the new test
alone, which must pass, and the full suite plus the new test, which must add no
failures compared with the baseline. The baseline is recorded once per commit.
Tests that already fail on the default branch are tolerated but flagged
(`baseline_red`).

`make sandbox-check` checks every seeded bug: the reproducing test fails on the
unpatched code, the known-good patch passes both checks, and a known-bad (no-op)
patch is rejected. Result: 15/15.

## Code context (no RAG)

RAG is out of scope. For each in-app frame (innermost first), `code_context.py`
parses the checked-out file with `ast` and takes:
- the enclosing function or method, found by line number, or by name if the line moved;
- the module header (imports and top-level constants, which bugs often depend on);
- the module's existing test file, so generated tests follow project conventions.

On the 15 seeded bugs, the first chunk is the buggy function every time (15/15).
`tests/test_live_context_coverage.py` checks this against the running mock.
