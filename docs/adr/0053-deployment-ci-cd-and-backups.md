# ADR 0053: Deployment stack, CI/CD and backups

- Status: Accepted (FR-049)
- Date: 2026-12-18

## Context

Blueprint §18.1 lists the Compose services of the go-live VM, §18.2 asks for CI with lint, types,
tests and image builds, a staging deploy on merge to `main` and manual approval for production, and
§16 asks for a daily PostgreSQL dump, object-storage versioning, 30 days of retention and a restore
tested before go-live (A12). The owner decided on 17 Dec 2026 that staging is this laptop (rootless
podman, 127.0.0.1 only) until a server is chosen, and waived A1 (five staging nights, blueprint 3.11).
The laptop has podman 4.9 but no Docker, no `docker-compose` and no `podman-compose`; nothing can be
installed system-wide. Build sessions never push, create repositories or GitHub environments.

## Decision

1. **One stack file and two overlays** (Appendix A names `compose.{dev,staging,prod}.yml`):
   `docker/compose.stack.yml` holds every service; `compose.staging.yml` and `compose.prod.yml` add
   the settings file, published ports and user mapping. The stack includes `compose.parser.yml`
   (FR-048). podman-compose 1.6.0 is a pinned **dev** dependency in `.venv` (GPL-2.0, never in the
   runtime image or `requirements.txt`); Docker Compose reads the same files on a server.
2. **Three images** as Appendix A names them: `Dockerfile.web` (python:3.14-slim by digest, the hashed
   `requirements.txt`, `pg_dump` and `pg_restore` 16, uid 10002), and `Dockerfile.crawl` and `Dockerfile.llm`
   built `FROM` it. Playwright's official image (§18.1) ships an older Python than 3.14, so the crawl
   image installs Chromium with the pinned Playwright and adds Xvfb; the worker runs under `xvfb-run`
   (ADR 0030). The Claude Code CLI is pinned to 2.1.352 and to the SHA-512 of its npm package.
   Images are tagged with the commit; nothing is pushed to a registry (none is chosen).
3. **Networks.** `backend` is internal (PostgreSQL, Redis, S3 reach nothing outside); processes that
   need the internet also join `egress`; only Caddy faces clients. Workers that open documents or build
   bundles (`worker-process`, `worker-default`, `telegram`) mount the parser socket and join `scanner`.
   `metrics` shares Prometheus's network namespace, because the page listens on 127.0.0.1 (ADR 0041).
   Redis runs with `noeviction` and an append-only file; exactly one Beat keeps its schedule on a
   volume (ADR 0011).
4. **Object storage is SeaweedFS 4.58**, the server the storage tests already use (ADR 0008), with an
   SSE key from the secrets folder. `manage.py storage_setup` switches on versioning and two lifecycle
   rules at every deploy: old versions 30 days, `runs/` 14 days (§16, ADR 0030). `--create` makes the
   bucket on staging only; production's bucket is made by an admin, as ADR 0008 requires.
5. **Staging on the laptop.** `make staging-up` runs `tools/deploy.sh staging`: main only, clean tree,
   images built, PostgreSQL ready, `migrate`, `storage_setup --create`, `up -d`, `/health/ready`
   checked. Internal secrets are made once in `~/.config/tenderscout/staging` (700/600) and never
   printed; the Claude token is given by a person. App containers run as uid 10002 with
   `userns_mode: keep-id:uid=10002`, so the laptop user's mode-600 files stay closed and readable.
   Caddy serves `tenderscout-staging.localhost:8443` with its own CA. The Telegram bot runs only when
   `NOTIFY_CHANNELS` has `telegram` (profile). Staging's e-mail goes to a Mailpit in the stack.
   `DEPLOY_ONLY` starts a subset, for trials without Beat and the crawler.
6. **CI/CD.** `ci.yml` keeps `checks` (make check, gitleaks), `security` (Semgrep, SCA) and `release`,
   and adds `images` (builds all three), `deploy-staging` (push to `main`, needs every gate, runs on the
   laptop's self-hosted runner labelled `tenderscout-staging`, and only when the repository variable
   `STAGING_RUNNER` is `true`, so no job waits for a runner that does not exist) and
   `deploy-production` (`workflow_dispatch` only, needs every gate, environment `production`, whose
   required reviewers are the manual approval). `tools/deploy.sh prod` refuses to run outside that job
   and on anything but `main` or a `v*` tag. The owner's one-time GitHub setup is in
   `docs/deployment.md`.
7. **Backups.** Beat sends `ops.backup` at `backup.cron` (01:15) to the default queue: `pg_dump -Fc`
   into the `backups` volume (file mode 600; the password only in `PGPASSWORD`), restored into a new
   throwaway database, every table counted, the throwaway database dropped, then dumps older than
   `backup.keep_days` (30) removed. Nothing is pruned when the restore fails; a failure is told to the
   owner and the System Admin once a day (`backup_failed`). `manage.py backup run|restore-check|list`
   does the same by hand. A12 is the test that restores a dump of the test database.
8. **A1 is measured anyway.** `manage.py staging_nights` counts the consecutive Nairobi days on which
   each enabled portal had as many SUCCEEDED main runs as its cron has times, and no failed, halted or
   skipped run.

## Consequences

- The deploy builds the images on the machine it deploys to (about 20 minutes the first time); a
  registry can be added later without changing the stack.
- The web image copies `pg_dump` and `pg_restore` 16 from the stack's own pgvector:pg16 image (same
  Debian, pinned by digest) instead of Debian's `postgresql-client` 17: a dump made by `pg_dump` 17
  carries `SET transaction_timeout`, which a 16 server refuses on restore. The image's round trip
  found this on 2026-12-18. The PostgreSQL project's apt repository was the first choice but could
  not be reached from the build machine. Move client and server together when PostgreSQL is upgraded.
- The Claude worker is not limited to Anthropic's addresses (§18.1): Compose has no per-host egress
  rules. On the production server that needs a host firewall or an egress proxy; open for the server.
- A dump on the laptop's disk does not survive the disk. Copying dumps off the machine is a person's
  job until a server with off-site storage exists (`docs/deployment.md`).
- `tasks/__init__.py` now imports `tasks/monitoring.py`: a worker started from the package registered
  `monitoring.check` only by chance before (found while wiring Beat's backup entry).
- The CI deploy jobs have not run: there is no GitHub repository yet. Their first run is the proof.
