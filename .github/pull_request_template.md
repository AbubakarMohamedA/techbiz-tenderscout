<!-- Every PR is a D-16 walkthrough record (Std p.142). Checklist from Playbook 3D §7.1 and §7.4.
     PR title: Conventional Commit with the change ID, e.g. "fix(api): reject expired permits [CR-0052]". -->
## Change
- Change ID (D-08): CR-
- Requirement IDs (D-03): REQ-
- S3 requirement IDs affected: S3-
- Contract changed? yes / no (if yes: `api/openapi.yaml` changed first; `info.version` bumped; breaking? yes / no)
- Database changed? yes / no (if yes: new `db/migrations/V*.sql` or changed `db/procedures/R__*.sql`; DBA reviewer added)
- Hard-coding added? yes / no (if yes, D-14 ref: HC-   )
- New dependency? yes / no (if yes: purpose, licence, maintenance, Team Lead approval; `tools/lock.sh` run)

## Common checklist (3D §7.1)
- [ ] Change ID in the commit and in the D-12 change list of every changed module; header fields 1–11 present (§4.2)
- [ ] OpenAPI changed **first**; no unapproved breaking change (§5.x.4)
- [ ] Data access only through the repository and stored procedures, or under the approved D-18 deviation; **no SQL built from strings** (§4.4)
- [ ] Session information (`SessionUserId`, `CorrelationId`, `BatchRunId`) passed to every procedure call
- [ ] Authorisation declared on every new route **and** object-level check after loading the record (§4.12 B-2, B-3)
- [ ] Explicit request and response models; unknown fields rejected; no raw entities returned (B-4)
- [ ] Errors from the catalogue, rendered as Problem Details; no stack traces or internal details (§4.5)
- [ ] Logs structured; no personal data, tokens or secrets; security events logged (§4.5)
- [ ] Outbound calls have timeouts, retries only when idempotent, and response validation (B-7)
- [ ] No hard-coded values without a D-14 reference (§4.10)
- [ ] New dependency justified, licence checked, lockfile updated (§4.7)
- [ ] Tests added: unit, role switching, error cases; test IDs in names (§4.11)
- [ ] Classes and functions within the size thresholds, or a reason given (§4.2)
- [ ] User-facing messages in English and Kiswahili catalogues (§4.8)

## Django checklist (3D §7.4)
- [ ] View has explicit permission classes beyond the default (`required_scopes` plus an object rule such as `CanListOwnApplications`), or is a `PublicEndpoint` with a reviewed `public_reason`
- [ ] Object permission checked for detail views; list results filtered by scope (the procedure takes the caller's ID); creates check the parent
- [ ] Serializer lists `fields` explicitly (no `__all__`, no `exclude`); server-set fields read-only; separate input (`StrictInputSerializer`) and output serializers
- [ ] No f-strings, `%` or `.format()` in SQL; procedures called through `common.db.fetch_all()` with bound parameters
- [ ] Side effects in `transaction.on_commit()`
- [ ] Settings read from the environment through `common/env.py`; `tools/check-deploy.sh` still clean
- [ ] Database changes are reviewed SQL migrations in `db/` (this kit has no Django model migrations, ADR 0002); reversible or with a written roll-forward

## Evidence
- [ ] `tools/verify.sh` passed locally (paste the last line)
- [ ] CI green: checks, database, contract, security

## Reviewers
Someone other than the author (S3-SSC-06). CODEOWNERS adds the DBA (`db/`), the Security lead (auth,
rate limits, configuration, logging) and the Team Lead (shared middleware).
