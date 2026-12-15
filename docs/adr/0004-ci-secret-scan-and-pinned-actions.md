# ADR 0004: CI secret scan with the gitleaks CLI; CI actions and tools pinned (D-18)

- Status: Proposed (approve at Gate 0)
- Date: 2026-12-13 (remediation R24; CI push checklist G-02, G-05, G-06, G-07, G-10)
- Deciders: Head of ICT; Team Lead; Security lead

## Context

- The workflow scans for secrets in CI (S3-SEC-27) and says that a substitute for a named tool needs a D-18 ADR.
- Remediation R19 moved the step to `gitleaks/gitleaks-action` v3.0.0, because v2 runs on Node 20, which
  GitHub removed from its runners on 2026-09-23. The action needs a paid licence key
  (`GITLEAKS_LICENSE`) for repositories owned by an organisation. The kits become 17 private repositories in
  the MCDA organisation (checklist G-01), so the key would be a cost for 17 repositories, with terms to check
  and a key to rotate.
- Actions referenced by a tag (`@v4`) or a branch (`@main`) can be moved by whoever controls the action's
  repository. In March 2026 the `aquasecurity/trivy-action` tags were hijacked this way (GHSA-69fq-xp46-6x23).
  GitHub's hardening guide says a full commit SHA is the only immutable reference. Most actions were still on
  their Node 20 majors. Some tools were fetched as "newest on the day", and `ubuntu-latest` changes image
  by itself. The playbooks ask for pinned toolchains (3D §6: "All tools are pinned in the lockfile or the
  pipeline image"; 1S S1-SUP-04; 3S S3-SSC-03, S3-SSC-11).

## Decision

1. **Secret scan: the gitleaks CLI instead of `gitleaks/gitleaks-action`.** It is the same scanner (MIT
   licence) with the same rules and the kit's `.gitleaks.toml`. The step:
   - downloads release **8.30.1** (`gitleaks_8.30.1_linux_x64.tar.gz`) from the gitleaks GitHub release;
   - checks its SHA-256 (`551f6fc8…5766`, from the release's `gitleaks_8.30.1_checksums.txt`, written in the
     workflow) with `sha256sum --check --strict` and stops if it differs;
   - runs `gitleaks git --no-banner --redact --exit-code 1 .` over the **full history** (`fetch-depth: 0`).
   `GITLEAKS_LICENSE` and `GITHUB_TOKEN` are no longer passed to the step.
2. **Every action is pinned to a full 40-character commit SHA**, with its version as a trailing comment
   (`# v7.0.1`), at its current Node 24 major. The SHAs were read with `git ls-remote` (annotated tags
   dereferenced) and the release notes of each new major were checked: no input this workflow uses was
   removed or renamed.

   | Action | Version | Commit |
   |---|---|---|
   | `actions/attest-build-provenance` | v4.2.2 | `4d101475d8b2…` |
   | `actions/checkout` | v7.0.1 | `3d3c42e5aac5…` |
   | `actions/setup-python` | v7.1.0 | `6d4fd22b2046…` |
   | `actions/upload-artifact` | v7.0.2 | `cf430e030ddb…` |

3. **Renovate keeps the pins current:** `renovate.json` extends `helpers:pinGitHubActionDigests`.
4. **Fixed runner image:** `ubuntu-24.04` instead of `ubuntu-latest`.
5. **Tools CI downloads are pinned:**
   - semgrep **1.186.0** (`pipx run --spec semgrep==1.186.0 semgrep …` / `pipx install semgrep==1.186.0`), the version the kits were verified with
   - `tufin/oasdiff:v1.43.0@sha256:ffd1d130…4214` (the multi-architecture index digest; was untagged)

## Consequences

- No licence key is needed; the scan works the same in user and organisation repositories.
- The CLI scans the whole history on every run. The action scanned only a pull request's commits, so the CLI
  is stricter. It writes no pull-request comment; the finding is in the job log (secrets redacted).
- Renovate does not know `GITLEAKS_VERSION`/`GITLEAKS_SHA256`. To update gitleaks, change both together from
  the new release's checksums file, in one reviewed pull request.
- A moved tag can no longer change what CI runs. Updating an action is now a visible pull request (Renovate).
- Nothing here has run on GitHub yet; the first CI run (checklist G-11) is the proof.
