# ADR 0052: Security and private-data controls

- Status: Accepted
- Date: 2026-12-18 (FR-048)

## Context

Blueprint §16 asks for secrets in a secret manager, AES-256-GCM encryption of the Compliance Register, staff profiles
and registration tracker, no private documents anywhere, CI secret scanning, a non-privileged parser without secrets,
and ClamAV. Open points:

- No secret manager is chosen, and staging is the owner's laptop (owner's decision, 17 Dec 2026).
- Which columns are "private", and how sealed values work with the audit log and alerts that copy them.
- How the parser is reached, and what bounds a hostile file. On 18 Dec 2026 a test sent a PDF bomb through real OCR
  (`ocrmypdf --jobs 2`, 8 GiB address-space cap per process, applied only after the child booted). It grew to 5.8 GB
  and the out-of-memory killer stopped it on a 7.6 GB laptop.
- ClamAV is not installed on the laptop.

## Decision

1. **Secrets are files named by `<NAME>_FILE`.** Laptop: `~/.config/tenderscout/`, mode 600. A file of ours that other
   users can read is refused. Docker secrets, Vault Agent and Doppler all give files. A manager that does not plugs in
   as a `common.secret_files.SecretReader`. Errors never hold the path or the value.
2. **Sealed values are `enc:v1:<key id>:<base64>`** (AES-256-GCM, `common.crypto`). The table and column are
   authenticated data, so a value opens in its own column only. Plain text is padded to 64 bytes so that "true" and
   "false" look alike. `DATA_ENCRYPTION_KEY` holds keys one per line: the first seals, all open. `data_encryption
   rotate` re-seals and `check` reports counts only. Whole columns use `EncryptedField`. JSON rows (the audit log's
   old and new values, register alerts in `notification`) seal single values (`PrivateJSONField`). Nothing searches
   sealed values in SQL. Migration 0006 seals existing rows and is reversible.
3. **The parser is a separate process, and on servers a separate container** (`docker/compose.parser.yml`): no network,
   no variables, no secrets, read-only root, all capabilities dropped, a non-root user, and only the socket volume.
   The image holds `documents` and `parser` only, and neither imports Django or settings. The worker treats each
   answer as hostile: it must have a fixed shape and size, and file names come from the worker. Without a socket
   (laptop, tests) the same child runs locally with a clean environment.
4. **Memory is capped before the child's first instruction.** `programs.run(max_memory=…)` sets `RLIMIT_AS`, CPU,
   file-size and core limits in `preexec_fn`, so OCR and LibreOffice inherit them. The cap is **2 GiB per process**,
   and OCR runs `--jobs 1`, so at most the parser, ocrmypdf and one of tesseract/gs hold memory at once. Two
   parsers fit the container's 6 GB, and a test checks that. Tests never run real OCR on hostile input: a fake heavy
   child (`bytearray(1 GiB)` under a 256 MiB cap) proves the cap and its inheritance.
5. **ClamAV runs as a clamd daemon reached by INSTREAM** (TCP or Unix socket); nothing is started locally. Without a
   scanner, deployed settings fail closed (`ScannerMissing`, no file read) and development logs `scan.skipped`. A
   "limits exceeded" reply counts as unscanned, not clean. Tests fake clamd.
6. **gitleaks** (pinned config `.gitleaks.toml`) blocks `compliance_status.yaml`, exports and secrets. A test runs it
   over the history, and `tools/check-config-guards.sh` refuses tracked status files.

## Consequence

- `DATA_ENCRYPTION_KEY_FILE` and `TENDERSCOUT_PARSER_SOCKET` are required on staging and production. Losing the key
  loses the register, so it is kept by two admins (§16.1).
- Register code compares sealed fields in Python, never in SQL.
- A scanned tender page that needs more than 2 GiB for OCR fails as `ConversionFailed` instead of taking the machine.
  Raise `isolated.MAX_MEMORY` only together with the container's `mem_limit`.
- FR-049 includes `compose.parser.yml` in the stack and runs gitleaks in CI.
