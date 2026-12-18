PY := .venv/bin/python
PIP := .venv/bin/pip

.PHONY: venv install up down db backend frontend seed test test-backend test-agent test-targets repo-map inspect sandbox-check

venv:
	python3.11 -m venv .venv

install: venv
	$(PIP) install -r backend/mock_sentry/requirements-dev.txt -r backend/agent/requirements-dev.txt
	cd frontend && npm install

up:            ## postgres + mock-sentry + frontend in Docker
	docker compose up -d --build

down:
	docker compose down

db:            ## only postgres in Docker (run backend/frontend locally)
	docker compose up -d postgres

backend:       ## mock Sentry API on :8000 (local, against dockerised postgres)
	cd backend/mock_sentry && MOCK_SENTRY_DATABASE_URL=postgresql://sentry:sentry@localhost:5432/mock_sentry \
		../../$(PY) -m uvicorn app.main:app --reload --port 8000

frontend:      ## mock Sentry UI on :5173
	cd frontend && npm run dev

seed:          ## trigger all seeded bugs and post real tracebacks
	cd backend/mock_sentry && ../../$(PY) -m scripts.seed_errors --reset

test: test-backend test-agent test-targets

test-backend:
	cd backend/mock_sentry && ../../$(PY) -m pytest -q

test-agent:
	cd backend/agent && ../../$(PY) -m pytest -q

test-targets:  ## target repo suites must pass on the buggy code
	for d in target_repos/*/; do (cd $$d && ../../$(PY) -m pytest -q -p no:cacheprovider) || exit 1; done

repo-map:      ## seed project_repo_map (local bare remotes built from target_repos/)
	cd backend/agent && ../../$(PY) -m agent.cli seed-repo-map --local

inspect:       ## make inspect ISSUE=13 -> repo + stack frames + code context
	cd backend/agent && ../../$(PY) -m agent.cli inspect $(ISSUE)

sandbox-check: ## phase 3 exit check: known-good vs known-bad patches for all 15 bugs (needs Docker)
	cd backend/agent && ../../$(PY) -m scripts.check_sandbox
