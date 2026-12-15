# ADR 0004: CI secret scan with the gitleaks CLI; CI actions and tools pinned

- Status: Accepted (kept from the K09 kit, adapted in FR-001)
- Date: 2026-12-15

## Context

- CI must block secrets (blueprint §12.3, §16). The kit chose the gitleaks CLI over
  `gitleaks/gitleaks-action`, whose current version needs a paid licence key in repositories owned
  by an organisation.
- Actions referenced by a tag (`@v4`) or a branch can be moved by whoever controls the action's
  repository (the 2026 `aquasecurity/trivy-action` tag hijack, GHSA-69fq-xp46-6x23). A full commit
  SHA is the only immutable reference. `ubuntu-latest` changes image by itself.

## Decision

1. **Secret scan: the gitleaks CLI.** CI downloads release 8.30.1, checks its SHA-256 from the
   release's checksums file with `sha256sum --check --strict`, and runs
   `gitleaks git --config .gitleaks.toml --redact --exit-code 1 .` over the full history.
   Locally `tools/verify.sh` runs `gitleaks dir` on the working tree.
2. **Every action is pinned to a full commit SHA** with its version as a comment: `actions/checkout`
   v7.0.1, `actions/setup-python` v7.1.0, `actions/upload-artifact` v7.0.2,
   `actions/attest-build-provenance` v4.2.2 (the kit's pins, unchanged).
3. **Renovate keeps the pins current** (`helpers:pinGitHubActionDigests`).
4. **Fixed runner image** `ubuntu-24.04`; semgrep pinned to 1.186.0; the osv-scanner image pinned by digest.

FR-001 removed the kit's database and contract jobs (no stored procedures, no public API contract;
ADR 0001, ADR 0002); the `checks` job now runs `make check`.

## Consequences

- No licence key is needed. The CLI scans the whole history on every run and writes no PR comment;
  findings are in the job log, redacted.
- Renovate does not know `GITLEAKS_VERSION`/`GITLEAKS_SHA256`: update both together by hand.
- There is no GitHub repository yet, so the workflow has not run. Its first run is the proof.
