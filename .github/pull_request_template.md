<!-- One FR per pull request (README §4). Title: "FR-0xx: <FR title>". -->
## Change
- FR: FR-0
- Blueprint sections: §
- New dependency? yes / no (if yes: purpose, licence, pinned in `pyproject.toml`, `tools/lock.sh` run)
- New model or migration? yes / no (if yes: names follow blueprint §7; migration reversible)
- ADR added? yes / no

## Checklist
- [ ] Every listed test of the FR written first, tagged `@pytest.mark.fr("FR-0xx")`, and seen failing
- [ ] `make check` green (Ruff, format, mypy strict, pytest, coverage >= 85%)
- [ ] `tools/verify.sh` green (guards, deploy check, Semgrep, gitleaks, pip-audit)
- [ ] No SQL built from strings; data access through Django models or bound parameters only
- [ ] Every new route is staff-only, or a `PublicEndpoint` with a reviewed `public_reason`
- [ ] No secrets, certificates, staff names or client contacts in code, tests, fixtures or docs
- [ ] No live services in tests; e-GP and PPIP not contacted (rule R6)
- [ ] Logs carry no tokens, secrets or personal data
- [ ] Register checklist ticked only for what was done and seen; ACCEPTANCE.md updated if needed

## Evidence
- [ ] Last lines of `make check` and `tools/verify.sh` pasted below
