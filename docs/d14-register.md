# D-14 hard-coding register

Annex 9: avoid hard-coding; where a value cannot be avoided, get the BSA's written approval (Std p.142;
master §5; 3D §4.10). Each entry is referenced from the module header field "Hard-coding approval" and
next to the value (`D-14: HC-nnn`). `tools/check-traceability.sh` fails if code references an entry that
is not here, or an entry is referenced nowhere (3D §8).

Most limits are **configuration with a default** (`src/common/env.py` reading the `CITIZEN_API_*`
environment): the default is listed so the BSA approves the starting value, and the environment can
change it within the ceiling that HC-004 enforces.

The numbers match the NestJS kit (`3-Web-Backend/Nodejs-Express-NestJS`) so a reviewer can compare the
two. HC-008 there is the connection-pool idle timeout; Django has no pool of its own here (each worker
keeps one connection for `DB_CONN_MAX_AGE`, which is under HC-001), so HC-008 is not used in this kit.

| ID | Where | Values | Why it is fixed in code or SQL | Approved by (BSA) | Date | Review |
|---|---|---|---|---|---|---|
| HC-001 | `src/common/env.py`, `src/common/throttling.py`, `src/common/middleware.py`, `src/applications/services/page_cursor.py`, `src/common/logging.py`, `src/config/settings/base.py`, `config/environments/*.env` | Defaults: page size 20, maximum page size 100 (`S3-API-16`); 1,000 requests/min per client and 100/min per user (ICTA defaults [ERP Annex 3 §3.2.4, p.39], `S3-SEC-16`); 1,000/min per IP before authentication; one-minute window; token age 60 min (`S3-IAM-04`); database connect timeout 3 s and connection reuse 60 s (`DB_CONN_MAX_AGE`, 0..600); cache socket timeouts 2 s; longest cursor 200 characters; longest logged string 200 characters | Safe defaults for configuration (the environment overrides them); the length caps and timeouts are input-size, log-size and fail-fast limits, not business rules | | | On any value change; yearly with the ICTA limits |
| HC-002 | `db/procedures/R__core_usp_application_list_by_applicant.sql` | `p_limit` 1..101 (maximum page size 100 + 1 look-ahead row) | Defence in depth: the database refuses values the application should never send, even if configuration is wrong | | | With HC-001 |
| HC-003 | `db/setup/roles.sql` | `statement_timeout = 5s` for the service login | Bounds every call the service makes (`S3-SEC-16`); set by the DBA per role, not per request | | | After the first load test (P3 §14.3) |
| HC-004 | `src/common/env.py` (ceilings, `_shared_rules`) | Ceilings the service refuses to start without: token age 1..60 min; client limit ≤ 1,000/min; user limit ≤ 100/min; IP limit ≤ 1,000/min; page size ≤ 100; algorithms RS256, PS256, ES256, EdDSA only; in test, UAT and production: SQL driver, `verify-full` TLS to the database, an `https` JWKS URL and issuer, TLS in front of the process, a `rediss://` cache and a secret-key file | The start-up check (3D §5.3.5) must not itself be configurable, or a wrong setting could switch it off | | | When ICTA changes a limit |
| HC-005 | `db/migrations/V0002__seed_reference_data.sql` | Status codes `RECEIVED`, `IN_REVIEW`, `APPROVED`, `REJECTED` (contract values `received`, `inReview`, `approved`, `rejected`) and two example services, in English and Kiswahili | Reference data lives in tables (3D §4.10); the seed is the first version of those tables. **Replace the services with the MCDA's catalogue** | | | Each change to the status model or catalogue |
| HC-006 | `src/config/settings/base.py` | Request body held in memory at most 100 kB (`DATA_UPLOAD_MAX_MEMORY_SIZE`, `FILE_UPLOAD_MAX_MEMORY_SIZE`); at most 100 form fields | Input-size limit (OWASP "Set request size limits"); a feature that needs more raises it for its own view only | | | When a feature needs larger bodies |
| HC-007 | `src/common/auth.py` | IdP key set (JWKS): fetch timeout 5 s, cache 10 min; clock tolerance 30 s | Bounds the wait on the IdP and how fast a rotated key is picked up; agree with the IdP operator | | | When the IdP's key-rotation policy is known |
| HC-009 | `gunicorn.conf.py` | Gunicorn: whole request 30 s, graceful stop 30 s, keep-alive 5 s, request line 4,094 bytes, 50 header fields of at most 8,190 bytes, 4 workers by default | Slow-request (Slowloris) and oversized-header protection; keep-alive below the load balancer's idle timeout | | | With the load balancer settings and the first load test |

Protocol values (HTTP header names, the HSTS `max-age` of one year from the OWASP cheat sheet, RFC 9457
member names, the TLS 1.2 minimum) are standards, not business values, and are not listed (3D §4.10).
