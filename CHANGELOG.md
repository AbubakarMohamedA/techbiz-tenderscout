# Changelog

All notable changes to TenderScout, newest first ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/)).
Each entry names the FR it belongs to (docs/FR_REGISTER.md). The history of the K09 kit this
project started from is in git (commit 7ef918a) and is not repeated here.

## [Unreleased]

### Added
- FR-002: database schema. All 47 tables of blueprint §7, §7.1 and those defined next to their
  features (§5.4, §8.4, §8.6, §9.6, §11.9, §12.2, §13.9, §15.10) as Django models in
  `tenderscout.db.models`, with the blueprint's table, column and constraint names, CHECKs,
  unique keys, the `one_chosen_fact` partial index and `vector(1024)` columns; reversible migration
  `0002_schema` (creates pgvector). Dev and tests on PostgreSQL 16 with pgvector in a local container
  (`tools/dev-db.sh`, `make db`, started by `make check`; `docker/compose.dev.yml`; CI service).
  ADRs 0006 and 0007.
- FR-001: project skeleton from the K09 Django kit. Typed settings from environment variables
  (blueprint Appendix B; `TENDERSCOUT_` names for the web settings) and from `config/keywords.yaml`,
  `methods.yaml` and `settings.yaml` (Appendix C, §9.7, §18.3), checked at start-up with every problem
  named and no value shown; secrets also from `*_FILE`. Django auth, sessions, admin and a custom user
  model (`tenderscout.User`, table `app_user`); staff-only API by default; health probes. `make check`,
  `make quality`, `make live`; `.env.example`; CI updated to the new gates. ADRs 0001–0005.

### Removed
- FR-001: the kit's example feature, stored-procedure layer and its tools, citizen identity-provider
  login and dev IdP, Kiswahili gate, document-header and traceability gates, copied playbooks and
  governance files, and the kit ADRs that no longer apply.
