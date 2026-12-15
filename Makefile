# TenderScout make targets (README §3.1).
#   make check     ruff, format check, mypy, pytest with coverage >= 85 (run by tools/fr_commit.sh)
#   make quality   slower AI-quality tests on the evaluation set (blueprint §19.1)
#   make live      live checks against real services; run deliberately, never in CI
#   make verify    every local gate: check plus the deploy check, config guards and pip-audit
#   make db        start the local PostgreSQL 16 with pgvector for dev and tests (tools/dev-db.sh)
# The first target run creates .venv with Python 3.14 (PYTHON overrides the interpreter) and installs
# the hashed dev lockfile; it reinstalls whenever requirements-dev.txt changes.

PYTHON ?= python3.14
VENV := .venv
BIN := $(VENV)/bin
STAMP := $(VENV)/.installed
PYTEST_COV := --cov=src --cov-report=term-missing --cov-fail-under=85

.PHONY: check quality live verify venv db

check: $(STAMP)
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .
	$(BIN)/mypy
	tools/dev-db.sh start
	$(BIN)/pytest $(PYTEST_COV) -m "not live and not quality"

# Exit code 5 means "no tests collected": until the evaluation set and live checks exist, that is a pass.
quality: $(STAMP)
	$(BIN)/pytest -m quality || test $$? -eq 5

live: $(STAMP)
	$(BIN)/pytest -m live || test $$? -eq 5

verify: $(STAMP)
	tools/verify.sh

venv: $(STAMP)

db:
	tools/dev-db.sh start

$(STAMP): requirements-dev.txt
	test -x $(BIN)/python || $(PYTHON) -m venv $(VENV)
	$(BIN)/python -c 'import sys; sys.exit(sys.version_info[:2] != (3, 14))' \
		|| { echo "$(VENV) is not Python 3.14: remove it and run make again"; exit 1; }
	$(BIN)/python -m pip install --quiet --disable-pip-version-check --require-hashes --no-deps -r requirements-dev.txt
	$(BIN)/python -m pip check
	touch $(STAMP)
