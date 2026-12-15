# ADR 0003: Departures from the playbooks that Django, the machine or this kit's scope force (D-18)

- Status: Proposed (approve at Gate 0)
- Date: yyyy-mm-dd (kit prepared 2026-12-10)
- Deciders: Team Lead, Security lead (items 1–6, 9–11), DBA (item 2)

Each item names the rule, what the kit does instead, and why. All are listed in `Project-Kits/PROGRESS.md`
§4 for the playbook owners.

## 1. Authentication: the IdP's tokens, validated with PyJWT; not Simple JWT

**Rule.** 3D §5.3.5 "Authentication": validate the IdP's JWT access tokens with a maintained library;
Simple JWT needs a D-18 record if the backend issues tokens itself; access-token lifetime ≤ 60 minutes
(`S3-IAM-02`, `S3-IAM-04`).

**Decision.** `common.auth.IdpJwtAuthentication` (a DRF authentication class) calls PyJWT with an
algorithm allow-list (RS256, PS256, ES256, EdDSA; never `none` or HMAC: IT-040, IT-041), issuer,
audience, `typ` at+jwt, required `exp`/`nbf`/`iat`/`sub`, a maximum lifetime of 60 minutes and a 30-second
clock tolerance. Keys come from the IdP's JWKS over https with a 5-second timeout and a 10-minute cache
(HC-007). Simple JWT is not used: it is built to **issue** tokens, and this service only validates the
IdP's. **dev only:** `tools/dev_idp.py` writes a key pair to the git-ignored `.dev-idp/` and signs test
tokens; `common/env.py` refuses `CITIZEN_API_AUTH_JWKS_FILE` outside dev (UT-050).

## 2. Two extra apps, `common` and `health`, beside the bounded-context app

**Rule.** 3D §5.3.2 shows `config/` and one app per bounded context (`permits/`).

**Decision.** Cross-cutting code (authentication, permissions, throttles, middleware, Problem Details,
logging, settings check, the procedure-call helper, the Kiswahili catalogue) is in `src/common/`; the
probes are in `src/health/`. Neither holds business rules or models. HTTP-level tests are also in a
root `tests/` folder (`tests/api/`, `tests/integration/`), because they exercise the whole project rather
than one app; unit tests stay in each app's `tests/` as 3D shows.

## 3. No `DEFAULT_PAGINATION_CLASS`; keyset paging in the procedure

**Rule.** 3D §5.3.4: "A cursor paginator with a maximum page size is the default pagination class".

**Decision.** `DEFAULT_PAGINATION_CLASS` is `None`. DRF's `CursorPagination` works on querysets; this kit
has none (ADR 0002). Paging is a keyset cursor (`applications/services/page_cursor.py`) passed to the
procedure, with a default and maximum page size from configuration (20 / 100, HC-001; `S3-API-16`), a
look-ahead row and a 200-character cursor limit. The behaviour 3D asks for (cursor, maximum page size)
is kept; only the class is different. A view that pages a queryset (under an ORM deviation) uses
`CursorPagination` with `max_page_size`.

## 4. Rate limits: the kit's own fixed-window throttles with contract headers; burst at the gateway

**Rule.** 3D §5.3.5 "Rate limits": `DEFAULT_THROTTLE_CLASSES` and `DEFAULT_THROTTLE_RATES` set to the
ICTA defaults, a shared cache, `NUM_PROXIES` behind a proxy (`S3-SEC-16`, `S3-SEC-17`, `S3-API-12`).

**Decision.** `ClientRateThrottle` (1,000/min per OAuth client) and `UserRateThrottle` (100/min per user)
are DRF throttles in `DEFAULT_THROTTLE_CLASSES`, with the rates from configuration capped by HC-004
instead of `DEFAULT_THROTTLE_RATES` strings. They use a fixed one-minute window in the Django cache
(Redis over TLS in shared environments) because DRF's `SimpleRateThrottle` keeps a list of timestamps per
key and cannot give the `X-RateLimit-Limit/Remaining/Reset` headers the contract promises. A
`PreAuthRateLimitMiddleware` adds 1,000/min per client address **before** authentication, so token
guessing is limited too. If the cache is unreachable, requests are refused with `503 MAINTENANCE`
(fail closed; UT-132, REL-06), never let through. The ICTA 20% burst allowance is left to the API
gateway.

## 5. Kiswahili catalogue compiled by the kit's own `.mo` writer (superseded 2026-12-13)

**Superseded 2026-12-13** (Project-Kits R23, review decision #57 "Reverse"): GNU gettext is now on the
build machine (`msgfmt` 0.21 verified) and on CI (`apt-get install gettext`), so the kit uses Django's
standard `django-admin compilemessages`, run from `src/` without settings so it compiles exactly
`src/*/locale`: in `tools/verify.sh` (before the localisation gate), `tools/smoke.sh`, the release build
`tools/build-release.sh` (REL-02, and REL-11 proves the running release answers in Kiswahili) and the CI
`checks`, `database` and `release` jobs. `tools/compile_messages.py` and its test UT-031 are deleted (ID
retired); the PO parser the localisation gate needs moved into `tools/check_l10n.py` (UT-030, UT-034), which
now also fails when the built `.mo` is missing or does not carry every translation in its `.po` (UT-181).
**`django.mo` is no longer committed** (`.gitignore` `*.mo`): every build makes it, the release artefact
carries it, and 3D asks only for Django's translation framework (§5.3.9), not for a committed binary, so
the `.po` is the one source. Verified 2026-12-13: the catalogue built by `msgfmt` holds the same 12
entries as the old home-made `.mo`, and the Kiswahili tests (UT-065, IT-012, IT-016, IT-056, SMK-10,
SMK-13) pass unchanged. This is no longer a departure. The original text follows.

**Rule.** 3D §5.3.9: Django's translation framework (`gettext`) holds English and Kiswahili messages.

**Decision.** Messages are marked with `gettext_lazy` and translated in
`src/common/locale/sw/LC_MESSAGES/django.po` exactly as Django expects. `django-admin compilemessages`
needs GNU gettext's `msgfmt`, which the build machine did not have, so `tools/compile_messages.py` writes
the `.mo` file (the GNU format, read by Python's own `gettext`: UT-031) and `--check` fails if it is
stale. The compiled `django.mo` is committed. Teams with gettext installed may use `compilemessages`.

## 6. Settings: one `CITIZEN_API_` prefix, checked at start-up; secrets only from files

**Rule.** 3D §5.3.2 "Settings" and §5.3.5 "Secret key": settings per environment from the environment;
`SECRET_KEY` from the secrets manager; a missing required value raises at start-up (§4.6).

**Decision.** Every setting the service reads is a `CITIZEN_API_*` variable, parsed once by
`common/env.py` into a frozen `ServiceConfig` (unknown values refused, ceilings from HC-004, safe rules
for test/UAT/production). Secrets (`SECRET_KEY`, database and cache passwords) are accepted **only** as
`*_FILE` paths to mounted files, never as values (UT-051). `SECRET_KEY_FALLBACKS` (key rotation) is not
wired yet: README §7 item 7.

## 7. `CsrfViewMiddleware` kept, though the API uses no cookies

**Rule.** 3D §5.3.5 "CSRF": token-authenticated APIs do not use cookies, so CSRF does not apply.

**Decision.** The middleware stays (with secure, HTTP-only CSRF cookies), because `check --deploy`
warns without it and the gate is "no warnings". It has no effect on bearer-token requests: DRF's
authentication class does not enforce CSRF, and the service sets no cookies.

## 8. HSTS preload, and `DEBUG = False` in development too

**Decision.** Production settings send HSTS for one year with `includeSubDomains` and `preload`
(`check --deploy` asks for all three). Remove `SECURE_HSTS_PRELOAD` if the MCDA will not submit the
domain to the preload list. `DEBUG` is `False` in every settings module, including dev, so a developer
sees the same Problem Details as a client and no technical error page can ship (`S3-SEC-20`,
`S3-SEC-21`).

## 9. Gunicorn: own `Server` header, control socket off, TLS 1.2 floor

**Decision.** `gunicorn.conf.py` replaces the `Server` header with `mcda-api` (no product or version;
3D §4.12 B-8), turns off Gunicorn 27's runtime control socket (not needed in a container; least
privilege), and when `CITIZEN_API_TLS_MODE=service` serves TLS with a 1.2 minimum (`S3-SEC-26`). With
`proxy`, only the addresses in `CITIZEN_API_TRUSTED_PROXY_IPS` may set `X-Forwarded-*`.

## 10. Contract in `api/`, not `contract/`

**Rule.** KIT-CONVENTIONS puts the contract in `contract/`; 3D §4.1 puts it in `api/`.

**Decision.** The playbook wins: `api/openapi.yaml`; `contract/README.md` points there (same as K07 and
K08).

## 11. No `asgi.py`

**Rule.** 3D §5.3.2 shows `asgi.py / wsgi.py`.

**Decision.** WSGI with Gunicorn is the 3D default; the service has no long-lived connections, so the
generated `asgi.py` was removed to keep one entry point. Add it back with an ASGI server only when a
feature needs it.

## 12. Ruff and mypy target Python 3.12 until CI runs 3.14 (superseded 2026-12-12)

**Superseded 2026-12-12** (Project-Kits R06): the kit now runs and is verified on Python 3.14.6, Ruff's
`target-version` is `py314` and mypy's `python_version` 3.14, as 3D §5.3.7 says; `requires-python` is
`>=3.14`. This is no longer a departure. The original text follows.

**Rule.** 3D §5.3.7: `target-version = "py314"`.

**Decision.** `target-version = "py312"` and mypy `python_version = "3.12"`. With `py314`, `ruff format`
rewrites `except (A, B):` into the 3.14-only form without brackets (PEP 758), which fails on the 3.12
interpreter the kit was verified on (ADR 0001). The code has no other 3.14 dependence: `ruff check
--target-version py314` passes. Raise both to 3.14 when the team's machines and CI run 3.14.

## 13. Redis as a dependency

**Decision.** `redis` (the client library) is a runtime dependency so the shared rate-limit cache works
across Gunicorn workers and replicas (3D §5.3.5). Dev and test use Django's local-memory cache. The
cache server itself was not available on the build machine; only its failure path was tested (REL-06).

## 14. One reasoned Semgrep suppression: the dev IdP's P-256 key

**Rule.** 3D §6 step 5: SAST with Semgrep (`p/python`, `p/django`) and no unresolved finding.

**Decision.** The registry rule `python.cryptography.security.insufficient-ec-key-size` asks for P-384 or
larger. `tools/dev_idp.py` creates a P-256 key because it signs ES256 tokens, and ES256 is defined on
P-256 (RFC 7518 §3.4); ES256 is in the algorithm allow-list (HC-004) that the real IdP's tokens are checked
against. That one line carries `nosemgrep: <rule id>` with this reason; the tool is a dev stand-in and is
not in the release artefact. If the MCDA's IdP uses ES384/ES512, add it to the allow-list and move the dev
IdP with it. The other three findings of the first run (IT-040/IT-041 decoding tokens without
verification and a hard-coded HMAC secret in IT-041) were fixed in the tests, not suppressed.

## 15. Schemathesis in CI: opaque cursor, request ID, empty query values (added 2026-12-13, remediation R25)

**Rule.** 3D §6 step 4 (Schemathesis against the running app), `S3-SEC-03`, `S3-SEC-07`.

**Finding.** The first GitHub run (Schemathesis 4.35.3, `--checks all`) failed on ST202, `cursor=0`
matches the pattern but is answered 422, because the cursor is opaque and only cursors the service issued
decode; and ST201, a malformed `X-Request-ID` was accepted with 200 while the contract typed the header
`format: uuid`. The local re-run then found a third: `cursor=` (empty) was answered 200, because DRF
treats an empty form or query value for an optional field as absent.

**Decision.** The contract says on `cursor` that any value the service did not issue is answered 422, and
`schemathesis.toml` adds 422 to the statuses expected for a schema-valid request for
`listMyApplications` only; validation is unchanged. A malformed `X-Request-ID` keeps being ignored and
replaced, never rejected (all backend and full-stack kits do this); the request header is now a plain
string with that rule in its description (IT-127). `StrictInputSerializer` answers a declared query
parameter sent empty with 422, issue `blank` (IT-129). Undeclared methods already got 405 with `Allow`
from DRF; IT-128 now proves it for TRACE, QUERY, PUT and DELETE on every contract path. Schemathesis is
pinned to 4.35.3 in CI.
