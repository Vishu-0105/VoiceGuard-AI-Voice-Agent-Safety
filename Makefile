# VoiceGuard - one-command workflow.  `make run` is the primary entry point.
PYTHON      ?= python3
VENV        := .venv
PY          := $(VENV)/bin/python
export PYTHONPATH := src
FRONTEND_SRC := $(shell find frontend/src frontend/public -type f 2>/dev/null) frontend/index.html frontend/package.json frontend/package-lock.json frontend/vite.config.ts frontend/tailwind.config.js

.DEFAULT_GOAL := help
.PHONY: help run demo venv frontend init-db test test-frontend test-all adversarial benchmark benchmark-stress reports docker-build docker-run clean freeze-check

help:  ## list targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-17s %s\n", $$1, $$2}'

$(VENV)/.installed: requirements.txt requirements-dev.txt
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install --quiet --disable-pip-version-check -r requirements-dev.txt
	@touch $@

venv: $(VENV)/.installed  ## create the virtualenv and install pinned Python dependencies

frontend/dist/index.html: $(FRONTEND_SRC)
	@command -v node >/dev/null 2>&1 || { echo "ERROR: Node.js 20+ is required to build the frontend (or use 'make docker-run')."; exit 1; }
	cd frontend && npm ci --no-audit --no-fund && npm run build
	@touch $@

frontend: frontend/dist/index.html  ## install locked npm dependencies and build the web UI

init-db: venv  ## create the SQLite database and seed the default policies
	$(PY) -m voiceguard init-db

run: venv frontend init-db  ## build everything and start VoiceGuard at http://127.0.0.1:8000
	$(PY) -m voiceguard serve

demo: venv frontend init-db  ## like `run`, but pre-loads the bundled sample conversations
	$(PY) -m voiceguard serve --load-samples

test: venv  ## backend tests (unit, integration, edge cases, invariants, adversarial)
	$(PY) -m pytest tests

test-frontend: frontend/dist/index.html  ## frontend type-check and tests
	cd frontend && npm run typecheck && npm test

test-all: test test-frontend  ## everything

adversarial: venv  ## run all labelled adversarial scenarios and print metrics
	$(PY) -m voiceguard adversarial

benchmark: venv  ## standard benchmark suite (about 2 minutes on one core)
	$(PY) -m voiceguard benchmark --suite standard --output benchmarks/results/benchmark.json

benchmark-stress: venv  ## 100,000-conversation engine benchmark
	$(PY) -m voiceguard benchmark --suite stress --output benchmarks/results/stress.json

reports: venv  ## export JSON/CSV reports from the current database into reports/
	$(PY) -m voiceguard reports --output-dir reports

docker-build:  ## build the container image
	docker build -t voiceguard:1.0.0 .

docker-run:  ## run the container on http://127.0.0.1:8000 (data persisted in ./var)
	docker compose up --build

freeze-check:  ## verify the working tree is clean and print the commit SHA to submit
	@test -z "$$(git status --porcelain)" || { echo "Working tree is dirty: commit or stash first."; git status --short; exit 1; }
	@echo "Clean tree. Target commit SHA:"; git rev-parse HEAD

clean:  ## remove virtualenv, build output and local database
	rm -rf $(VENV) frontend/dist frontend/node_modules var .pytest_cache
