# ADR 0001: Start from the K09 Django kit; keep its safety gates, drop its government-API parts

- Status: Accepted
- Date: 2026-12-15 (FR-001)

## Context

The repository began as an unchanged copy of the K09 Django kit, made for public government APIs:
citizen login through an identity provider, stored procedures, a Kiswahili catalogue, document-header
and traceability gates, and copies of government playbooks. TenderScout is an internal tool for one
company (blueprint §1, §2), built on Django 6.1 and Python 3.14.

## Decision

Kept and adapted: settings per environment (`src/config`), the start-up settings check, JSON logging
with redaction, request IDs, security headers, Problem Details errors, rate limits (`src/common`), the
health probes (`src/health`), hashed lockfiles (`tools/lock.sh`), Ruff, mypy strict, Semgrep, gitleaks,
pip-audit, the deploy check, the configuration guards, the module-size check, the release build and
the pinned CI actions (ADR 0004).

Removed: the example `applications` feature with its SQL, API contract and contract tests; the
stored-procedure layer and its tools (ADR 0002); the citizen identity-provider login, token
authentication and dev IdP (replaced by Django login, ADR 0005); the Kiswahili gate and catalogue; the
document-header and traceability gates; `docs/playbooks`, `docs/governance`, the kit's D-14 register,
its guide `docs/KIT-README.md`, and kit ADRs 0001–0003. Kit ADR 0004 is kept and adapted.

## Consequences

- The bot inherits the kit's tested safety code instead of rewriting it.
- Government-only rules (D-12 headers, CR-numbered change control, Kiswahili) no longer apply; the
  FR register and `CHANGELOG.md` record changes instead.
- The kit's history stays in git (commit 7ef918a) for anyone who needs the removed parts.
