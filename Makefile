# TenderScout make targets (README §3.1).
#   make check     ruff, format check, mypy, pytest with coverage >= 85 (run by tools/fr_commit.sh)
#   make quality   slower AI-quality tests on the evaluation set (blueprint §19.1)
#   make evaluate  measure the bot against the golden fixtures (tests/golden, FR-075); LIVE=1 asks Claude
#   make live      live checks against real services; run deliberately, never in CI
#   make verify    every local gate: check plus the deploy check, config guards and pip-audit
#   make db        start the local PostgreSQL 16 with pgvector for dev and tests (tools/dev-db.sh)
#   make redis     start the local Redis for the job queue and run locks (tools/dev-redis.sh)
#   make mail      start the local catch-all mail server, http://127.0.0.1:8025 (tools/dev-mail.sh)
#   make staging-up    deploy the checked-out main as staging on this laptop (tools/deploy.sh, FR-049)
#   make staging-down  stop staging; its volumes and data are kept
# The first target run creates .venv with Python 3.14 (PYTHON overrides the interpreter) and installs
# the hashed dev lockfile; it reinstalls whenever requirements-dev.txt changes.

# Settings of this machine only, git-ignored; for example GOLDEN_SOURCE_DIR = /path/to/tender/work
-include local.mk

# The source texts of the golden fixtures: <TID>/text/*.txt. Third-party documents, never in Git.
# "none" says on purpose that this machine has no copy (CI): the citation test is then skipped.
GOLDEN_SOURCE_DIR ?= data/golden-sources
export GOLDEN_SOURCE_DIR

# The 15 real e-GP packs (<e-GP id>_<date>.zip) the pack reader is tested on (FR-071). Third-party
# documents, never in Git; "none" says on purpose that this machine has no copy (CI).
EGP_PACK_DIR ?= data/egp-packs
export EGP_PACK_DIR

PYTHON ?= python3.14
VENV := .venv
BIN := $(VENV)/bin
STAMP := $(VENV)/.installed
PYTEST_COV := --cov=src --cov-report=term-missing --cov-fail-under=85
# The tests use the fake Claude: a credential exported for `make evaluate LIVE=1` or `make live` is
# kept out of them, so no test holds a real token (ADR 0023).
NO_CLAUDE := env -u CLAUDE_CODE_OAUTH_TOKEN -u CLAUDE_CODE_OAUTH_TOKEN_FILE \
	-u ANTHROPIC_API_KEY -u ANTHROPIC_API_KEY_FILE

.PHONY: check quality evaluate golden-import live verify venv db redis mail staging-up staging-down

check: $(STAMP)
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .
	$(BIN)/mypy
	tools/check-module-size.sh
	tools/check-config-guards.sh
	shellcheck tools/*.sh
	tools/dev-db.sh start
	tools/dev-redis.sh start
	$(NO_CLAUDE) $(BIN)/pytest $(PYTEST_COV) -m "not live and not quality"

# Exit code 5 means "no tests collected": until the evaluation set and live checks exist, that is a pass.
quality: $(STAMP)
	$(BIN)/pytest -m quality || test $$? -eq 5

# Exit code 1 until every fixture is checked by a person and the go-live targets are met.
# Answers are read from tests/golden/recordings. LIVE=1 TENDERS=T04,T08 asks the bot's extractor
# (FR-020) for those tenders through the Claude queue, in subscription mode, and records the answers;
# it needs CLAUDE_CODE_OAUTH_TOKEN_FILE. A live run over all 21 tenders is refused: name them.
RECORDINGS := tests/golden/recordings
LIVE_ENV := DJANGO_SETTINGS_MODULE=config.settings.dev LLM_PRODUCTION_MODE=full LLM_AUTH_MODE=subscription
evaluate: $(STAMP)
	$(if $(LIVE),$(if $(TENDERS),,$(error LIVE=1 needs TENDERS=T04,T08: name the tenders to ask)))
	$(if $(LIVE),tools/dev-db.sh start && tools/dev-redis.sh start)
	$(if $(LIVE),$(LIVE_ENV)) PYTHONPATH=src $(BIN)/python -m tenderscout.evaluation report \
		--sources "$(GOLDEN_SOURCE_DIR)" --recordings $(RECORDINGS) $(if $(LIVE),--live --tenders $(TENDERS))

# Make the fixtures again from the analyses: make golden-import ANALYSES=/path/to/tender/analysis
golden-import: $(STAMP)
	PYTHONPATH=src $(BIN)/python -m tenderscout.evaluation import --analyses "$(ANALYSES)" --sources "$(GOLDEN_SOURCE_DIR)"

live: $(STAMP)
	$(BIN)/pytest -m live || test $$? -eq 5

verify: $(STAMP)
	tools/verify.sh

venv: $(STAMP)

db:
	tools/dev-db.sh start

redis:
	tools/dev-redis.sh start

mail:
	tools/dev-mail.sh start

# Staging is this laptop (owner's decision, 17 Dec 2026): the Compose stack in podman, 127.0.0.1 only.
staging-up: $(STAMP)
	tools/deploy.sh staging up

staging-down: $(STAMP)
	tools/deploy.sh staging down

$(STAMP): requirements-dev.txt
	test -x $(BIN)/python || $(PYTHON) -m venv $(VENV)
	$(BIN)/python -c 'import sys; sys.exit(sys.version_info[:2] != (3, 14))' \
		|| { echo "$(VENV) is not Python 3.14: remove it and run make again"; exit 1; }
	$(BIN)/python -m pip install --quiet --disable-pip-version-check --require-hashes --no-deps -r requirements-dev.txt
	$(BIN)/python -m pip check
	touch $(STAMP)
