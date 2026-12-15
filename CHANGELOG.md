# Changelog

All notable changes to this service are recorded here, newest first
([Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow SemVer). Every entry names
its change request ID (D-08), and the same ID is in the D-12 change list of every module it touched
(3D §4.2).

## [Unreleased]

### Changed
- CR-0001 (R25, 2026-12-13): first GitHub CI run, Schemathesis findings fixed. Schemathesis pinned to 4.35.3 in CI (`pipx run --spec schemathesis==4.35.3 schemathesis`) with a committed `schemathesis.toml` (`.gitignore` gains its local caches `/.schemathesis/` and `/.hypothesis/`). Contract (same wording in K07, K08, K09, K12): `cursor` documents that any value the service did not issue, even one matching the pattern, is answered 422 VALIDATION_ERROR (the cursor stays opaque; validation unchanged), and `schemathesis.toml` expects 422 for a schema-valid request to `listMyApplications` only; the `X-Request-ID` request header is a plain string whose description says a value that is not a UUID is ignored, never rejected, and a new UUID issued (was `format: uuid`, which made a fuzzer expect a 4xx); the API description says an undeclared method gets 405 METHOD_NOT_ALLOWED with `Allow`. **Fixed:** a declared query parameter sent empty (`cursor=`, `limit=`) was treated as absent (DRF) and answered 200; it is now 422 with issue `blank` (`StrictInputSerializer`; found by the local Schemathesis re-run). New IT-127 (malformed request ID → 200 with a new UUID), IT-128 (TRACE/QUERY/PUT/DELETE on every contract path → 405 with `Allow`), IT-129 (empty values → 422). ADR 0003 item 15.
- CR-0001 (2026-12-13): CI: the osv-scanner container image is pinned to `v2.7.1@sha256:a70ffffc…` instead of `:latest` (CI checklist G-07, missed by R24).
- CR-0001 (2026-12-13): `tools/verify.sh` takes the interpreter that creates `.venv` from `BOOTSTRAP_PYTHON` (was `PYTHON`), so `PYTHON` means only the interpreter the other tools run, as `check-deploy.sh`, `smoke.sh`, `lock.sh`, `test-int.sh` and `lib-throwaway-db.sh` read it (REMEDIATION §4 #142).
- CR-0001 (R24, 2026-12-13): CI before the first push (Project-Kits `review/CI-PUSH-CHECKLIST.md`): secret scan with the checksum-verified gitleaks CLI 8.30.1 instead of gitleaks-action (no licence key; ADR 0004); every action SHA-pinned at its Node 24 major; `ubuntu-24.04`; pinned semgrep 1.186.0, `tufin/oasdiff:v1.43.0@sha256:ffd1d130…4214`; Renovate `helpers:pinGitHubActionDigests`; `.gitignore` covers `*.pem`, `*.key`, `*.p8`.

### Added
- CR-0001: project created from the Project-Kits Django kit (Django 6.1 + DRF 3.18): "My applications"
  slice (`GET /api/v1/applications`) through middleware, IdP token authentication, throttles,
  deny-by-default permissions, a strict input serializer, service and repository to the stored procedure
  `core.usp_application_list_by_applicant`; RFC 9457 Problem Details; request ID; ICTA rate limits;
  `/health/live` and `/health/ready`; English and Kiswahili messages; IdP token validation with PyJWT;
  JSON logging with allow-list redaction; settings checked at start-up; hashed lockfiles; SQL
  migrations, roles and pgTAP tests; gate scripts; release check; CI in 3D §6 order; ADRs 0001–0003;
  D-14 register.

### Changed
- CR-0001 (R23, 2026-12-13, review decision #57): the Kiswahili catalogue is compiled by Django's
  standard `django-admin compilemessages` (GNU gettext `msgfmt`, 0.21 verified) in `tools/verify.sh`,
  `tools/smoke.sh`, `tools/build-release.sh` (REL-02) and CI (`gettext` installed on the `checks`,
  `database` and `release` runners); README §2/§3/§4/§5/§6. The home-made writer
  `tools/compile_messages.py` and its test UT-031 are removed (ID retired); its PO parser moved into
  `tools/check_l10n.py`, which now fails on a missing or stale built `.mo` (new UT-181). `django.mo` is
  no longer committed (`.gitignore` `*.mo`; the release artefact carries the built file). New REL-11: the
  running release answers in Kiswahili. ADR 0003 item 5 superseded; ADR 0001 lists gettext.
- CR-0001 (R16, 2026-12-13): `docs/playbooks/` copies replaced by the R16 versions of the playbooks (approved decisions P-01 to P-64 in Project-Kits `review/PLAYBOOK-DECISIONS.md`); copies held: 3, 3D, 3S, GEO-S, GEO-D. No code or configuration change: nothing in this kit contradicts the approved text.
- CR-0001: verified on Python 3.14.6 (3D §3.2; was 3.12.3). Ruff `target-version` `py314` and mypy
  `python_version` 3.14 (were 3.12; ADR 0003 item 12 closed), so `ruff format` writes the 3.14 `except`
  form in `applications/services/page_cursor.py` (PEP 758); `requires-python` `>=3.14,<3.16` (was
  `>=3.12`). `requirements.txt` re-locked on 3.14 with `tools/lock.sh` (pins kept; `typing-extensions`
  dropped, psycopg needs it only below 3.13: 12 runtime pins; `requirements-dev.txt` pins unchanged, 57).
  `tools/verify.sh` and `tools/build-release.sh` stop with a clear message on an interpreter older than
  3.14. README §2/§3/§7 item 1, ADR 0001, ADR 0003 item 12, CI comment updated.
- CR-0001: `tools/smoke.sh` and `tools/build-release.sh` print the PID of the service they start (still
  stopped by their EXIT trap); `tools/test-int.sh` and `tools/smoke.sh --sql` name their throwaway
  databases `kit_test_int_*` and `kit_test_smoke_*` (were `kit_int_*`, `kit_smoke_*`), as
  `tools/test-db.sh` already did.

### Fixed
- CR-0001 (R23, 2026-12-13): IT-015 failed at random when the generated request ID (hex) contained
  `abc`, the rejected `limit` value it checks is never echoed (seen once in `verify.sh`); the request ID
  is now removed from the body before that check (probed with a forced `…cabc311` request ID).
- CR-0001: `tools/build-release.sh --check` left Gunicorn (master and workers) running after every run:
  it backgrounded a shell function, so the PID it stopped was a subshell. `env -i` is now backgrounded
  itself (`$!` is the Gunicorn master), and new check REL-10 fails if the server still answers after its
  PID is stopped (probed: the old form fails REL-10).
- CR-0001: CI's SAST step (`.semgrep/` + `p/python` + `p/django`, first run locally) found 4 issues, so
  the stage would have failed: IT-040/IT-041 decoded tokens with `verify_signature` off and IT-041 used a
  hard-coded HMAC secret (they now re-use the payload of the token the test issued and a random secret);
  `tools/dev_idp.py` creates a P-256 key, which ES256 requires (RFC 7518 §3.4): one reasoned
  `nosemgrep` on that line (ADR 0003 item 14). 161 rules, 0 findings.
