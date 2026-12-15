# ADR 0001: Build the backend with Django 6.1 and Django REST Framework on Python (D-18 "Backend stack")

- Status: Proposed (approve at Gate 0)
- Date: yyyy-mm-dd (kit prepared 2026-12-10)
- Deciders: Head of ICT (decides); Team Lead, Security lead; Internal Audit/QA reviews (3D §3.3)

## Context

Annex 9 names SQL and .NET as the standard development platforms (Std pp.141–142); every stack in
Playbook 3D is a **departure** that needs this record (3D §3.1, §3.3 item 1). The project must fill in:
consumers, volumes, data classification, the ASVS level from S3 §3.1, and the in-house skills that will
maintain the service (Std 6.3.1.20, p.19; 6.3.1.34, p.25; 6.3.1.36, p.26).

Rationale to cite (master §7 item 1): free choice of language within interoperability and open standards
(Course p.69); the four-tier model with business and data logic separated (Course pp.8–9), which this kit
keeps by putting business rules in services and permission classes and all data access in stored
procedures (ADR 0002).

3D §3.1 lists Django with DRF as a choice when the team knows Python. Django has a published support
policy with LTS releases (3D §5.3.11), which lowers the upgrade risk compared with frameworks that have
none. DRF follows Django and has no separate support window.

## Decision

**Versions** (3D §3.2, checked 2026-12-05; current patches read from PyPI and python.org on 2026-12-10):

| Component | Pinned by 3D | In `pyproject.toml` / lockfiles / settings | Verified on this machine |
|---|---|---|---|
| Python | **3.14.x** | `.python-version` 3.14; CI `PYTHON_VERSION: '3.14'`; `requires-python = ">=3.14,<3.16"` (the code uses 3.14 syntax, PEP 758); Ruff `py314`, mypy 3.14 | **3.14.6** (uv-managed CPython, 2026-12-12, Project-Kits R06: every gate, both smoke runs and the release check). First built on 3.12.3 (2026-12-10). On 2026-12-10 python.org listed **3.14.11** (8 Dec 2026) as the newest 3.14 patch; the build machine's uv offered only 3.14.6: deploy on 3.14.11 or later |
| Django | **6.1.4** (2 Dec 2026 security release); plan 6.2 LTS (April 2027) | **6.1.4** (newest on PyPI) | 6.1.4 |
| Django REST Framework | latest 3.x listing Django 6.1 | **3.18.3** (newest; classifiers list Django 5.2, 6.0, 6.1) | 3.18.3 |
| Ruff | 0.16.x | 0.16.10 | format and lint gates |
| mypy + stubs | industry practice (3D §3.4, §5.3.7) | mypy 2.4.1, django-stubs 6.1.3, djangorestframework-stubs 3.18.2 | strict, 0 issues |
| pytest | 3D §5.3.6 | pytest 9.2.0, pytest-django 4.14.0, pytest-cov 7.1.0 | 80% floor |
| pip-audit | 3D §4.7 | 2.10.1 | both lockfiles |
| GNU gettext (`msgfmt`, build tool for `compilemessages`) | 3D §5.3.9 (Django's translation framework) | system package on the build machine and CI (`apt-get install gettext`); not a Python dependency | **0.21** (2026-12-13, Project-Kits R23); builds the git-ignored `django.mo` (ADR 0003 item 5) |
| PostgreSQL | not pinned by 3D | CI `postgres:16` | **16.16** server; pgTAP 1.3.4 (pure-SQL build, checksum-pinned). Match the MCDA's server |

**Project generation.** Created with `django-admin startproject config` and `startapp applications`
(Django 6.1.4), then reshaped to 3D §5.3.2: `src/` layout, settings package per environment, the
generated `settings.py` (with its insecure development key), `asgi.py`, models, admin and migrations
removed. ADR 0003 lists every platform departure.

**Architecture** (3D §5.3.2): one app per bounded context (`src/applications/`), thin view → strict input
serializer → service → repository protocol → SQL repository calling a stored procedure; separate output
serializer; one DRF `EXCEPTION_HANDLER` plus Django's `handler400/403/404/500` rendering Problem Details;
request-context middleware (`contextvars`); settings parsed and checked at start-up (`common/env.py`;
the process refuses to start if they are unsafe); deny-by-default permissions; ICTA throttles.

**Dependencies** (KIT-CONVENTIONS §5 item 9; only what the slice needs; all pinned with hashes in
`requirements.txt`, written by `tools/lock.sh`):

| Package | Purpose | Critical? (`S3-SSC-11` vetting) |
|---|---|---|
| `django`, `djangorestframework` (with `asgiref`, `sqlparse`) | HTTP, routing, middleware, settings, permissions, throttles, serializers | **Yes** (networking) |
| `psycopg[binary]` 3.3.10 | PostgreSQL driver for the stored procedures | **Yes** (data access) |
| `pyjwt[crypto]` 2.15.1 (with `cryptography`) | IdP access-token validation against the JWKS (`S3-IAM-02`) | **Yes** (authentication, crypto) |
| `redis` 8.2.0 | Shared rate-limit cache across workers and replicas (3D §5.3.5) | **Yes** (abuse control) |
| `gunicorn` 27.0.1 | WSGI server (3D §5.3.2) | **Yes** (networking) |
| dev: `ruff`, `mypy`, `django-stubs`, `djangorestframework-stubs`, `pytest`, `pytest-django`, `pytest-cov`, `pip-audit` | Gates and tests | No (not in the release venv; REL-03) |

`pip-tools` 7.7.0 is used only by `tools/lock.sh` and is not in the lockfiles. The lockfiles were
re-locked on Python 3.14 on 2026-12-12 (pins kept; `typing-extensions`, needed by psycopg only below
3.13, left the runtime lockfile). `pip-audit` reported no known vulnerabilities in either lockfile on
2026-12-10 and again on 2026-12-12.

**Tools** (3D §6): Django's `compilemessages` with GNU gettext, Ruff, mypy, Semgrep (kit rules + `p/python`, `p/django`), gitleaks, pip-audit,
osv-scanner, Spectral, oasdiff, Schemathesis, pgTAP, `cyclonedx-py`, GitHub build provenance.

## Consequences

- **Upgrade calendar** (3D §5.3.11): move from 6.1 to **6.2 LTS** between April and December 2027
  (6.1 support ends December 2027); upgrade DRF with Django after checking its supported range; stay on a
  Python that Django supports and python.org patches (3.14 to 2030-10). Patches monthly (Renovate);
  security patches within `S3-SEC-04` times.
- **Gaps on the machine that prepared the kit** (recorded in `Project-Kits/PROGRESS.md` §4): Python 3.14.6,
  not the newest 3.14 patch; no Redis server, so the Redis cache path is exercised only for its failure
  mode (REL-06); oasdiff (no release tag yet) and Schemathesis run in CI only. Everything else, including
  the database tests, the integration tests, the smoke test against PostgreSQL, Spectral, Semgrep with
  `p/python` and `p/django`, the licence report and the CycloneDX SBOM, ran locally.
- Hosting: Python containers on GoK hosting (3D §3.1; `S3-PRV-12`), Gunicorn with `gunicorn.conf.py`. The
  container image, signing and registry are README §7 items.
