# Changelog

All notable changes to TenderScout, newest first ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/)).
Each entry names the FR it belongs to (docs/FR_REGISTER.md). The history of the K09 kit this
project started from is in git (commit 7ef918a) and is not repeated here.

## [Unreleased]

### Added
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
