# Deployment, CI/CD and backups (FR-049, ADR 0053)

Blueprint §18.1–18.2 and §16. Staging is the owner's laptop until a server is chosen (owner's
decision, 17 Dec 2026). Production is configured here but not deployed in this stage.

## 1. The stack

`docker/compose.stack.yml` holds every service of §18.1; an overlay adds what differs:

| Overlay | Where | Settings | Published |
|---|---|---|---|
| `docker/compose.staging.yml` | this laptop, rootless podman | `config/environments/staging.env` | 127.0.0.1 only: 8443 (bot), 3001 (Grafana), 8026 (Mailpit) |
| `docker/compose.prod.yml` | a server, Docker or podman | `config/environments/production.env` | 80 and 443, Caddy only |

Services: `api` (Gunicorn), `worker-crawl` (Chromium under Xvfb, `-c 1`), `worker-default` (messages,
checks, bundles, the nightly backup), `worker-process` (`-c 2`), `worker-llm` (Claude Code CLI 2.1.352,
`-c 4`), `beat` (exactly one), `telegram` (one per token), `metrics`, `postgres` (16 + pgvector),
`redis` (`noeviction`, append-only file), `s3` (SeaweedFS with SSE-S3), `caddy`, `prometheus`, `grafana`,
and from `docker/compose.parser.yml` the `parser` (no network, no secrets) and `clamav`.

PostgreSQL, Redis and S3 are on the internal network `backend`, with no way out. The images are
`docker/Dockerfile.web`, `Dockerfile.crawl` and `Dockerfile.llm`, tagged with the commit being deployed.

## 2. Staging on this laptop

```bash
git switch main && git pull           # staging runs main only, with no uncommitted changes
make staging-up                       # tools/deploy.sh staging: build, migrate, bucket, start, health
make staging-down                     # stop; the volumes (database, files, backups) are kept
```

The first `make staging-up` makes the internal secrets in `~/.config/tenderscout/staging/` (folder
700, files 600): Django's key, the data encryption key, the database password and URL, the Redis URL,
the S3 keys and the SSE key, and Grafana's admin password. Nothing is printed. **Keep a copy of
`data_encryption_key` with the second admin (§16.1)**: without it the sealed register is lost.

One secret is given by a person, before the first start:

```bash
umask 077; cat > ~/.config/tenderscout/staging/claude_code_oauth_token   # paste the token, Ctrl-D
```

Add `telegram_bot_token` and `telegram_webhook_secret` there when the staging bot exists and
`telegram` is put in `NOTIFY_CHANNELS` (README, FR-043). The deploy refuses to start while a file that
`staging.env` names is missing.

Then: the bot at https://tenderscout-staging.localhost:8443 (Caddy's own certificate authority; the
browser warns once), Grafana at http://127.0.0.1:3001 (user `admin`), staging's e-mails at
http://127.0.0.1:8026 (none is delivered). `podman ps --filter name=tenderscout-staging` lists the
containers; `.venv/bin/podman-compose -p tenderscout-staging -f docker/compose.stack.yml -f
docker/compose.staging.yml logs api` shows a log (export `TENDERSCOUT_SECRETS` and
`TENDERSCOUT_IMAGE_TAG` first, or use `podman logs tenderscout-staging-api`).

The laptop must be on for the nightly runs; Beat catches up missed runs as §8.5 says.

## 3. CI/CD (.github/workflows/ci.yml)

| Job | When | What |
|---|---|---|
| `checks` | every push and pull request | `make check` (Ruff, format, mypy, pytest with coverage), guards, deploy check, gitleaks |
| `security` | every push and pull request | Semgrep, pip-audit, OSV, licences, SBOM |
| `images` | every push and pull request | builds the three images; nothing is pushed |
| `deploy-staging` | push to `main`, once `STAGING_RUNNER` is `true` | `tools/deploy.sh staging` on the laptop's runner |
| `deploy-production` | **Run workflow** only (manual) | waits for a reviewer of `production`, then `tools/deploy.sh prod` |
| `release` | version tags | runtime build, provenance |

A failing test, Ruff or mypy error fails `checks`, and every deploy job needs `checks`, `security`
and `images`. `tools/deploy.sh prod` refuses to run outside the job `deploy-production` and on
anything but `main` or a `v*` tag.

### One-time setup on GitHub (the owner)

The build sessions never push, create repositories or create GitHub environments. Once the repository
is on the organisation's GitHub:

1. **Settings → Environments → New environment `production`.** Under *Deployment protection rules*
   tick **Required reviewers** and add at least two people (§16.1: two admins). Optionally tick
   *Prevent self-review*. Under *Deployment branches and tags* choose *Selected* and add `main` and
   `v*`.
2. **New environment `staging`**, no reviewers, deployment branch `main` only.
3. **Settings → Actions → Runners → New self-hosted runner** on the staging laptop, run as the
   owner's user (rootless podman), with the labels `self-hosted`, `linux`, `tenderscout-staging`.
   Install it as a user service, not system-wide. Its checkout must be able to reach
   `~/.config/tenderscout/staging/`.
4. **Settings → Secrets and variables → Actions → Variables:** `STAGING_RUNNER` = `true`. Until then
   pushes to `main` do not try to deploy (no job waits for a runner that does not exist).
5. When the production server exists: a runner on it with the labels `self-hosted`, `linux`,
   `tenderscout-production`, and the secret manager writing the files of
   `/run/secrets/tenderscout` (names below), owned by uid 10002, mode 0400 (`postgres_password`,
   `s3.json`, `s3_sse_kek` and `grafana_admin_password` owned by root). Set `TENDERSCOUT_SITE` (the
   domain) and `CADDY_TLS` (the ACME account e-mail) in the runner's environment, and create the
   bucket by hand; `storage_setup` then switches on versioning and the retention rules.

Production's secret files are the `*_FILE` names of `config/environments/production.env` plus
`postgres_password`, `s3.json`, `s3_sse_kek` and `grafana_admin_password`; the deploy names any that
are missing.

## 4. Backups (§16, go-live check A12)

* **Database:** Beat sends `ops.backup` every night at `backup.cron` (01:15). It writes
  `tenderscout-<UTC time>.dump` (pg_dump custom format, mode 600) to the volume `backups`
  (`/var/backups/tenderscout`), restores it into a new throwaway database to prove it reads, counts
  every table's rows, drops the throwaway database and removes dumps older than `backup.keep_days`
  (30). A failure alerts the owner and the System Admin once a day.
* **Files:** the bucket has versioning on; replaced or deleted versions are kept 30 days, and `runs/`
  (HAR and run debug files) is deleted after 14 days. `manage.py storage_setup` sets this at every
  deploy.

By hand, in the stack (`podman exec -it tenderscout-staging-worker-default ...`):

```bash
python src/manage.py backup run                        # dump now, check the restore, prune
python src/manage.py backup list                       # the dumps, oldest first
python src/manage.py backup restore-check /var/backups/tenderscout/<file>.dump
```

Copy dumps off the machine as well (`podman cp tenderscout-staging-worker-default:/var/backups/tenderscout
.`): a backup on the same disk does not survive the disk.

### Restoring for real

1. `make staging-down` (or stop every app service), keep `postgres` running:
   `podman start tenderscout-staging-postgres`.
2. Into a new database, then swap names, so the old one stays until the new one is checked:
   ```bash
   podman exec -it tenderscout-staging-postgres createdb -U tenderscout tenderscout_restored
   podman exec -i tenderscout-staging-postgres pg_restore -U tenderscout -d tenderscout_restored \
     --no-owner --exit-on-error < tenderscout-<time>.dump
   podman exec -it tenderscout-staging-postgres psql -U tenderscout -d postgres -c \
     'ALTER DATABASE tenderscout RENAME TO tenderscout_old' -c \
     'ALTER DATABASE tenderscout_restored RENAME TO tenderscout'
   ```
3. `make staging-up`. The restored rows are sealed with the data encryption key of their time: use
   that key (`manage.py data_encryption check` says whether it opens everything).
4. Drop `tenderscout_old` once the bot works.

## 5. Go-live check A1

`manage.py staging_nights` counts the consecutive nights on which every scheduled run of both portals
succeeded (exit 1 while fewer than five). A1 was waived by the owner on 17 Dec 2026 (blueprint 3.11);
the command is there for whoever wants to measure the staging nights anyway.
