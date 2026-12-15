# Citizen API: Django 6.1 + Django REST Framework (Python) project template

A ready-to-copy Python backend for a government API built under **ICTA.6.003:2023**. It follows
Playbook 3 (Web Backend), 3S (Web Backend Standards) and 3D (Web Backend Development), section 5.3
(Django with Django REST Framework). The playbooks and both governance workbooks are inside, in `docs/`.

It ships one thin, working slice: **`GET /api/v1/applications`**, "My applications", a signed-in
citizen's own applications with their status. Middleware (security headers → request ID → pre-auth IP
limit) → DRF view (IdP token → client and user throttles → deny-by-default permissions) → strict input
serializer → service → repository → **stored procedure** (3D §4.4), with RFC 9457 errors,
`X-Request-ID`, ICTA rate limits, `/health/live` and `/health/ready`, English and Kiswahili, and the
migrations that create the tables and procedures.

## 1. Start a new project from this template

1. Copy this whole folder and rename it after the service. Run `git init` in the copy.
2. Read in order (master playbook, "Reading order"): `docs/playbooks/ICTA-Systems-Applications-Playbook.md`,
   then `PLAYBOOK-3-Web-Backend.md`, `PLAYBOOK-3S-Web-Backend-Standards.md`,
   `PLAYBOOK-3D-Web-Backend-Development.md` (§4 and §5.3 above all). The geospatial pair (GEO-S, GEO-D)
   applies if the service handles location data; the audit and testing playbooks guide D-10 and D-24.
3. Make fresh copies of the two workbooks in `docs/governance/` for this project
   (`Documentation_Tracker.xlsx`, D-01..D-58; `Document_Specifications.xlsx`). Mark D-17
   "Not applicable: API-only backend" (3D §3.3 item 3).
4. Replace the placeholders:

   | Placeholder | Where | Replace with |
   |---|---|---|
   | `mcda-citizen-api`, `citizen-api` | `pyproject.toml` (`name`), `config/environments/*.env` (`CITIZEN_API_SOURCE_SYSTEM`, `CITIZEN_API_AUTH_AUDIENCE`), `.github/workflows/ci.yml` (artefact name) | The service's package name, audience and source-system name |
   | `CITIZEN_API_` prefix | `src/common/env.py` (`PREFIX`), `config/environments/*.env`, `tools/*.sh` | The service's own prefix (3D §4.3) |
   | `example.go.ke` hosts | `config/environments/*.env` (`ALLOWED_HOSTS`, `PROBLEM_BASE_URL`, `DB_HOST`, `CACHE_URL`, `AUTH_ISSUER`, `AUTH_JWKS_URL`), `api/openapi.yaml` (`servers`) | The MCDA's API, database, cache and IdP hosts per environment |
   | `citizen_api`, `citizen_api_app`, `citizen_api_owner` | `config/environments/*.env`, `db/setup/roles.sql`, README §2 | The database and its two logins (service: EXECUTE only; owner: pipeline only) |
   | `CITIZEN_API_NUM_PROXIES`, `CITIZEN_API_TRUSTED_PROXY_IPS` | `config/environments/{test,uat,prod}.env`; the deployment | The number of proxies in front and their addresses |
   | `/etc/ssl/certs/mcda-db-*-ca.pem`, `/run/secrets/...` | `*_SSL_ROOT_CERT`, `*_FILE`, `CITIZEN_API_TLS_CERT_FILE`, `CITIZEN_API_TLS_KEY_FILE` | The CA that signs the database certificate; the mount paths of the secrets manager |
   | `<name or account>`, `yyyy-mm-dd`, `REQ-TBD`, `D-05 …` | D-12 headers in every file | Real authors, dates, requirement IDs (D-03) and design references (D-05) |
   | `api/openapi.yaml` | `api/` | The service's reviewed contract, written before the code (`S3-API-01`) |
   | `ref.service` rows | `db/migrations/V0002__seed_reference_data.sql` (HC-005) | The MCDA's service catalogue, reviewed in Kiswahili |
   | `security@example.go.ke` | `SECURITY.md` | The MCDA's reporting address |
   | `@mcda/…` teams | `.github/CODEOWNERS` | The MCDA's DBA, Security lead, Team Lead and API owner groups |

5. Get the four ADRs in `docs/adr/` signed at Gate 0 (the DBA signs ADR 0002), and the D-14 entries in
   `docs/d14-register.md` approved by the BSA.
6. Delete the example feature when the first real feature replaces it: `src/applications/`,
   `tests/api/test_applications.py`, `tests/integration/`, `db/procedures/R__core_usp_application_*`,
   the `core.application` table (in a new migration), the dev seed and the contract path.

## 2. Run it

Requires Python 3.14 (`.python-version`; verified on 3.14.6, ADR 0001; `tools/verify.sh` refuses an
older interpreter) and GNU gettext (`msgfmt`; `apt install gettext`) for Django's `compilemessages`,
which builds the Kiswahili catalogue `django.mo` from the committed `django.po` (the `.mo` is build output,
not committed; ADR 0003 item 5; verified with gettext 0.21). No database is
needed for a first run: the `memory` driver serves synthetic data. The government IdP is replaced on a
developer machine by `tools/dev_idp.py`, which writes an ES256 key pair into the git-ignored `.dev-idp/`
and signs short-lived test tokens; the service refuses that key file outside dev (UT-050).

```bash
python3.14 -m venv .venv                                    # or: uv venv --python 3.14 --seed .venv
.venv/bin/pip install --require-hashes --no-deps -r requirements-dev.txt
(cd src && ../.venv/bin/django-admin compilemessages)      # Kiswahili django.mo; again after editing a .po
.venv/bin/python tools/dev_idp.py citizen-demo-001          # creates .dev-idp/ on first use; prints a token
.venv/bin/python src/manage.py runserver 127.0.0.1:8000     # dev settings (config/environments/dev.env)
curl -H "Authorization: Bearer <token>" -H "Accept-Language: sw" http://127.0.0.1:8000/api/v1/applications
curl http://127.0.0.1:8000/health/ready
```

Synthetic subjects: `citizen-demo-001` (three applications), `citizen-demo-002` (none),
`citizen-demo-003` (one rejected). `tools/dev_idp.py citizen-demo-001 --scope reports:read` signs a token
without `applications:read` (403). `tools/smoke.sh` does all of this and checks 18 behaviours.

**With PostgreSQL** (stored procedures). `tools/smoke.sh --sql`, `tools/test-db.sh` and
`tools/test-int.sh` build and drop their own throwaway database; for a database you keep:

```bash
createdb citizen_api
psql -d citizen_api -v ON_ERROR_STOP=1 -v app_role=citizen_api_app -v owner_role=citizen_api_owner -f db/setup/roles.sql
psql -d citizen_api -c "GRANT CREATE ON DATABASE citizen_api TO citizen_api_owner"
psql -d citizen_api -c "ALTER ROLE citizen_api_app PASSWORD '<local only>'"   # put it in a 0600 file
PGDATABASE=citizen_api APP_ROLE=citizen_api_app MIGRATE_AS_ROLE=citizen_api_owner tools/db-migrate.sh
psql -d citizen_api -c 'SET ROLE citizen_api_owner' -f db/seed/dev_applications.sql
CITIZEN_API_DATA_DRIVER=sql CITIZEN_API_DB_PASSWORD_FILE=<that file> .venv/bin/python src/manage.py runserver
```

| Environment | `CITIZEN_API_ENV` | Settings module | Settings file | Data |
|---|---|---|---|---|
| dev | `dev` | `config.settings.dev` | `config/environments/dev.env` (read as defaults) | memory driver or local PostgreSQL; synthetic |
| test (QA/SIT) | `test` | `config.settings.production` | `config/environments/test.env` | PostgreSQL over `verify-full` TLS; synthetic (`S3-PRV-05`) |
| uat | `uat` | `config.settings.production` | `config/environments/uat.env` | as test; synthetic or de-identified |
| prod | `prod` | `config.settings.production` | `config/environments/prod.env` | production |

In shared environments the variables in the `.env` file are injected by the deployment, and the secret
key and the database and cache passwords are **files** mounted from the MCDA secrets manager
(`*_FILE`; `S3-SEC-27`). The service **refuses to start** if a setting is unsafe (memory driver or a
local key file outside dev, `http` IdP, database TLS below `verify-full`, a non-TLS cache, token age over
60 minutes, limits above the ICTA defaults, an algorithm outside the allow-list): it names the settings,
never their values (UT-040..UT-055, REL-08).

## 3. Check it before every push

```bash
tools/verify.sh               # every local gate, no database needed
tools/verify.sh --with-db     # adds the pgTAP tests and the integration tests on a local PostgreSQL
tools/smoke.sh                # runs the service and exercises the example feature over HTTP
tools/smoke.sh --sql          # the same against the stored procedures in a throwaway database
```

`tools/verify.sh` runs the local gates in 3D §6 order (Django column) and stops at the first failure:
install from `requirements-dev.txt` with `--require-hashes` and `pip check`; `ruff format --check`;
`ruff check` (3D §5.3.7 rules: `B`, `S`, `DJ`, `I`, `C90`, `PLR`, `UP`); mypy strict with the Django and
DRF stubs; D-12 headers (`.py`, `.sql`, scripts and settings); module size (250 code lines); configuration
guards; `django-admin compilemessages` (GNU gettext) builds the Kiswahili `.mo`, then English/Kiswahili
completeness and a current `.mo` (`tools/check_l10n.py`); traceability (every `S3-` ID exists in 3S,
every `HC-` reference is in the D-14 register, every test file a header names exists); pytest with the
80% coverage floor, which includes the URL-resolver permission audit (IT-100..IT-103) and the
contract-route test (IT-110); `manage.py check --deploy --fail-level WARNING` for test, UAT and prod
(`tools/check-deploy.sh`); `pip-audit` on both lockfiles. It ends with "All local gates passed."

CI (`.github/workflows/ci.yml`) adds secret scanning (gitleaks), SAST (`.semgrep/` + Semgrep `p/python`,
`p/django`), osv-scanner on the lockfiles, pgTAP and integration tests against a PostgreSQL service
container, `tools/smoke.sh --sql`, Spectral, `oasdiff` and Schemathesis on the contract, a licence report
and the CycloneDX SBOM. Locally, the same SAST, secret, OSV and Spectral checks are (Spectral needs
Node; keep npm's cache inside the kit, for example `npm_config_cache=.tools/npm`):

```bash
semgrep scan --metrics=off --config .semgrep/ --config p/python --config p/django --error
gitleaks dir . --no-banner
osv-scanner scan source --lockfile requirements.txt --lockfile requirements-dev.txt
npx --yes @stoplight/spectral-cli@6 lint --ruleset api/spectral.yaml --fail-severity=warn api/openapi.yaml
```

After changing a pin in `pyproject.toml`, run `tools/lock.sh` (needs `pip-tools` in `.venv`) and commit
both lockfiles.

## 4. Release

Tag `vMAJOR.MINOR.PATCH`. The `release` job runs only after every gate passed, in the protected
`production` environment: `tools/build-release.sh --check` creates a fresh virtual environment from
`requirements.txt` only (hashes required; no development tool may be importable), compiles the Kiswahili
catalogue with `django-admin compilemessages` (GNU gettext on the build machine) and byte-compiles `src/`,
and starts Gunicorn once with `config/environments/prod.env`, stand-in secrets and a throwaway
certificate (it must serve TLS 1.2+ and refuse plain HTTP, answer `/health/live`, fail closed on
`/health/ready` and on the API without its database and cache, send the security headers, leak no secret
into the log, refuse an unsafe setting, stop cleanly, and answer in Kiswahili for `Accept-Language: sw`:
REL-01..REL-11). The job then packages `src/` (with the compiled `.mo`),
`gunicorn.conf.py` and the lockfile and attests its build provenance (`S3-SSC-07`). Run the same script
locally before tagging. Nothing is signed with a key on a developer machine; signing keys and deployment
credentials come only from the MCDA secrets manager. The **same** artefact goes to test, UAT and
production (`S3-SSC-09`); production only after D-36 is signed and the CAB and DBA approvals are recorded
(3D §6 step 8).

Deployment order: `tools/db-migrate.sh` with the pipeline login → start the new version with
`gunicorn -c gunicorn.conf.py` (3D §5.3.10) → switch traffic when `/health/ready` is 200. Route only
`/api/*` through the public gateway: `/health/live` and `/health/ready` are for the load balancer
(`S3-API-18`), and the gateway applies the 20% burst (ADR 0003 item 4).

## 5. Layout (3D §4.1, §5.3.2)

```
├── README.md  CHANGELOG.md  SECURITY.md  renovate.json  .python-version  schemathesis.toml
├── pyproject.toml                     # dependencies, Ruff, mypy, pytest and coverage settings
├── requirements.txt                   # runtime lockfile with hashes (tools/lock.sh)
├── requirements-dev.txt               # runtime + development tools, with hashes
├── gunicorn.conf.py                   # WSGI server: TLS mode, timeouts, request limits (HC-009)
├── conftest.py                        # shared pytest fixtures
├── api/                               # openapi.yaml (the published contract), spectral.yaml
├── contract/README.md                 # points to api/ (ADR 0003 item 10)
├── config/environments/               # dev.env, test.env, uat.env, prod.env (non-secret)
├── src/
│   ├── manage.py
│   ├── config/
│   │   ├── settings/                  # base, dev, test, production
│   │   ├── urls.py                    # /api/<version>/, /health/; Problem Details handlers
│   │   └── wsgi.py
│   ├── common/
│   │   ├── env.py  config_types.py    # CITIZEN_API_* settings, ceilings, shared-environment rules
│   │   ├── auth.py                    # IdP token validation with PyJWT (JWKS)
│   │   ├── permissions.py             # ScopePolicy (deny by default), PublicEndpoint
│   │   ├── throttling.py              # ip, client and user limits; fail closed
│   │   ├── middleware.py              # X-Request-ID, traceparent, access log, pre-auth limit
│   │   ├── context.py                 # request context (contextvars)
│   │   ├── errors.py  problems.py     # error catalogue; the one Problem Details renderer (S3-API-09)
│   │   ├── db.py                      # stored-procedure call helper (bound parameters only)
│   │   ├── http.py                    # JSON-only content negotiation, response metadata
│   │   ├── logging.py                 # JSON formatter, allow-list redaction
│   │   ├── locale/sw/LC_MESSAGES/     # django.po (Kiswahili); django.mo is built, git-ignored
│   │   └── tests/
│   ├── applications/
│   │   ├── api/                       # views.py (thin), serializers.py (strict in, explicit out), permissions.py, urls.py
│   │   ├── services/                  # list_my_applications.py, page_cursor.py
│   │   ├── repositories.py            # protocol, SQL repository (stored procedure), memory repository (dev)
│   │   ├── domain.py                  # dataclasses
│   │   └── tests/
│   └── health/                        # /health/live, /health/ready
├── db/
│   ├── setup/roles.sql                # service login (EXECUTE only) and owner login
│   ├── migrations/                    # V0001 tables, V0002 reference data (applied once)
│   ├── procedures/  functions/  triggers/   # repeatable R__ files (DBA-owned)
│   ├── templates/                     # select and change procedure templates (Std Annex 9, p.142)
│   ├── seed/                          # synthetic dev data
│   └── tests/                         # pgTAP
├── tests/api/  tests/integration/  tests/support/
├── tools/                             # verify, check-*, lock, smoke, build-release, db-migrate, test-db, test-int, dev_idp, l10n
├── docs/adr/  docs/d14-register.md  docs/governance/  docs/playbooks/
└── .github/  .semgrep/                # CI, PR template, CODEOWNERS; SAST rules
```

`.venv/`, `.tools/` (pgTAP SQL build fetched by `tools/fetch-pgtap.sh`, checksum-pinned), `.dev-idp/`
and `build/` are created locally and git-ignored.

## 6. What the template already does (and where)

| Requirement | Where | Tests |
|---|---|---|
| D-12 header on every module (3D §4.2) | every `.py` and `.sql` file; `tools/check-headers.sh` | gate |
| Stored procedures behind a repository, bound parameters only, session information (3D §4.4; `S3-SEC-06`) | `src/applications/repositories.py`, `src/common/db.py`, `db/procedures/` | UT-080..UT-086, UT-140..UT-143, pgTAP UT-201..UT-211, IT-120..IT-126 |
| Service login has EXECUTE only, no table rights; audit rows append-only (`S3-SEC-23`, `S3-PRV-11`) | `db/setup/roles.sql`, `db/migrations/V0001…`, `db/triggers/` | pgTAP UT-240..UT-247, IT-123 |
| IdP tokens: JWKS, algorithm allow-list, `iss`, `aud`, `typ`, `exp`, lifetime ≤ 60 min (`S3-IAM-01`..`-04`) | `src/common/auth.py` | UT-100, UT-101, IT-030..IT-042, SMK-05, SMK-15 |
| Deny by default: every view declares scopes or is a reviewed public endpoint (`S3-SEC-12`) | `src/common/permissions.py`, `REST_FRAMEWORK` in `base.py` | UT-120, UT-121, IT-100..IT-103 |
| Object-level: only the caller's own rows (`S3-SEC-11`) | token subject → service → procedure; `CanListOwnApplications` | UT-152, UT-180, IT-014, pgTAP UT-201, SMK-12 |
| Unknown and repeated query fields rejected; explicit output fields (`S3-SEC-07`, `S3-SEC-13`) | `src/applications/api/serializers.py` | IT-015, SMK-13 |
| RFC 9457 Problem Details with `code`, `requestId`, `timestamp`; no internals (`S3-API-09`, `S3-SEC-21`) | `src/common/errors.py`, `src/common/problems.py` | UT-060..UT-065, IT-050..IT-057, SMK-05, SMK-13, SMK-16 |
| Contract fuzzing (Schemathesis 4.35.3, CI): undeclared methods get 405 with `Allow`; a malformed `X-Request-ID` is ignored, never rejected; empty query values and cursors the service did not issue get 422 (`S3-SEC-03`, `S3-SEC-07`, `S3-API-15`; ADR 0003 item 15) | `schemathesis.toml`, `src/applications/api/serializers.py`, `api/openapi.yaml` | IT-015, IT-052, IT-127, IT-128, IT-129 |
| `X-Request-ID` on every response, in every log line and in the procedure call (`S3-API-15`, `S3-OPS-02`) | `src/common/middleware.py`, `src/common/context.py` | UT-020, UT-021, IT-011, IT-062, SMK-03, SMK-06, SMK-08 |
| ICTA rate limits per client and per user, pre-auth IP limit, `429` + `Retry-After`, fail closed (`S3-SEC-16`, `S3-API-12`) | `src/common/throttling.py`, `PreAuthRateLimitMiddleware` | UT-130..UT-132, IT-017..IT-019, IT-063, SMK-18, REL-06 |
| Cursor pagination with a maximum page size (`S3-API-16`) | `services/page_cursor.py`, the service | UT-150, UT-151, UT-160..UT-162, IT-013, IT-020, SMK-11 |
| Structured JSON logs, allow-list redaction, control characters escaped, security events (`S3-OPS-02`..`-05`) | `src/common/logging.py` | UT-001..UT-009, IT-070, IT-071, SMK-17 |
| Security headers (HSTS, CSP, nosniff, frame denial, no-store), JSON only, request size limits, `check --deploy` clean (`S3-API-17`, `S3-SEC-20`, `S3-SEC-16`) | `src/config/settings/`, `src/common/http.py`, `gunicorn.conf.py` | IT-060, IT-061, SMK-04, `tools/check-deploy.sh`, REL-06 |
| Health probes (`S3-API-18`) | `src/health/`, `core.usp_health_ping` | IT-001..IT-004, IT-124, SMK-01, SMK-02, REL-04, REL-05 |
| English and Kiswahili (3D §4.8, §5.3.9) | `src/common/locale/`, `ref.*` labels; `tools/check_l10n.py` | UT-030, UT-032..UT-034, UT-181, UT-065, IT-012, IT-016, IT-056, SMK-10, SMK-13, REL-11 |
| Safe configuration or no start; prod cannot use the fake backend or plain connections (3D §4.6) | `src/common/env.py`, `config/environments/`, `tools/check-config-guards.sh` | UT-040..UT-055, REL-08 |
| Contract and routes are the same set (`S3-API-01`) | `api/openapi.yaml` | IT-110, IT-111 |
| SAST rules: SQL string building, cursors outside the helper, TLS verification off, eval/pickle/shell, `__all__` serializers, `AllowAny`, `csrf_exempt`, `DEBUG = True`, `random` for secrets, environment reads outside settings (3D §5.3.7) | `.semgrep/django.yml` (10 rules) | probed with a planted file |

Test IDs: `UT-` unit and pgTAP, `IT-` HTTP (DRF's `APIClient` through the whole middleware stack) and
integration, `SMK-` smoke, `REL-` release check. They are in the test names so D-15 and D-24 can be
produced from the JUnit (`build/test-results/` in CI) and TAP reports.

## 7. Still to do in each real project

1. ~~**Run on Python 3.14**~~ Done 2026-12-12: verified on 3.14.6, Ruff `py314` and mypy 3.14 (ADR 0003
   item 12). Deploy on the newest 3.14 patch (python.org listed 3.14.11 on 2026-12-10; the build machine
   had only 3.14.6).
2. **Identity provider.** Point `CITIZEN_API_AUTH_ISSUER`, `_AUTH_AUDIENCE` and `_AUTH_JWKS_URL` at the
   government IdP, agree the key-rotation times (HC-007) and the scopes; vet PyJWT (`S3-SSC-11`).
   `tools/dev_idp.py` is not in the release artefact.
3. **Container image** (3D §5.3.10): minimal Python 3.14 base pinned by digest, install with
   `--require-hashes` in a builder stage, non-root, read-only root file system, no compilers; image scan;
   CycloneDX from the image; cosign signature with the MCDA key; private registry; admission control.
4. **Contract:** replace the placeholder `api/openapi.yaml` with the reviewed contract; publish it; add
   Pact provider verification when the first consumer publishes a pact (3D §6 step 4).
5. **First write operation:** idempotency keys (`S3-API-10`), row-version concurrency and `412`
   (`S3-API-11`), `transaction.atomic()` with the outbox row and `on_commit()` side effects (3D §5.3.3),
   a strict input serializer per write, and the oversized-body and unknown-field tests (3D §5.3.6).
6. **Shared rate-limit cache:** Redis with TLS in every shared environment (configured; not tested against
   a real Redis on the build machine), and the 20% burst at the gateway (ADR 0003 item 4).
7. **Secret-key rotation:** add `SECRET_KEY_FALLBACKS` from mounted files (3D §5.3.5 "Secret key").
8. **Observability:** OpenTelemetry traces with W3C propagation (`S3-OPS-08`), RED metrics and SLO alerts
   (`S3-OPS-09`), log shipping to the append-only store (`S3-OPS-06`), logging inventory (`S3-OPS-01`).
   No observability SaaS without the residency check (`S3-PRV-12`).
9. **Outbound calls** (none yet): `httpx` or `requests` with connect and read timeouts, retries for
   idempotent calls only, a circuit breaker, a host allow-list and response validation (3D §5.3.4; B-7).
10. **Licence allow-list** (D-49) for the CI licence report, and a `security.txt` if the API is public
    (`S3-SEC-05`).
11. **Reviews before release:** Kiswahili review of `src/common/locale/sw/LC_MESSAGES/django.po` and the
    `ref.*` labels by a Kiswahili speaker (3D §4.8); DAST and API fuzzing beyond Schemathesis
    (`S3-SEC-03`); load test against the P3 §14.3 budgets (k6) and Gunicorn worker sizing (3D §5.3.8).
12. **Django 6.2 LTS** between April and December 2027 (3D §5.3.11).
