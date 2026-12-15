# ADR 0011: Scheduler, run locks and run records

- Status: Accepted
- Date: 2026-12-15 (FR-007)

## Context

Blueprint §5.3 and §6.1 ask for Celery with Redis, Beat schedules in Africa/Nairobi, one run per
portal at a time (a Redis lock with a TTL) and a `crawl_run` row per run. They do not give the TTL,
the values of `crawl_run.mode` and `status` (§8.5 names only `FAILED` and `HALTED`), or what happens
to jobs missed while the bot was down. The crawlers and the other jobs are built by later FRs.

## Decision

1. **Schedule from the settings.** `beat_schedule()` turns `config/settings.yaml` and `MAIN_RUN_CRON`
   into `CELERY_BEAT_SCHEDULE`. No database-backed schedule: a change needs a restart of Beat. Cron
   fields are expanded to numbers, because our settings accept forms that Celery refuses (7 for
   Sunday, `5/20`). If both day of month and weekday are set, both must match (Celery's rule).
2. **Missed jobs are dropped, not piled up.** Beat starts a job at most 1 hour late, and a job that
   waited 4 hours in the queue is discarded. Recovering a missed night is FR-016's work (§8.5).
3. **Queues.** `crawl.*` tasks go to the `crawl` queue (one worker process); the rest use Celery's
   default queue until their FRs need more (§18.1). No result backend yet.
4. **Lock.** `PortalLock` is redis-py's lock with a 30-minute TTL. The run renews it with every
   `progress()` call, so the TTL only has to outlast the longest back-off between two pages (about 13
   minutes, R7). After a crash the portal is free before the 02:00 catch-up. A run that lost its lock
   gets `LockLost` and must stop. If Redis is down, no run starts.
5. **Run records.** `portal_run()` takes the lock, writes the row and closes it. Modes: `MAIN`,
   `CATCH_UP`, `HISTORY`, `MIDDAY`. Statuses: `RUNNING`, `SUCCEEDED`, `FAILED`, `HALTED`, `SKIPPED`.
   There is no CHECK constraint, as §7 has none. A refused run leaves no row. A row still `RUNNING`
   when the next run of that portal starts was cut off by a crash and becomes `FAILED`. A failed run's
   `notes` hold the exception's class only, as its message may contain text of a web page.
6. **Placeholders do not look like success.** Until the crawlers exist, a scheduled crawl records
   `SKIPPED` for each portal. The catch-up task starts no run, because only FR-016 knows which portal
   needs one. Reminders, digest and re-index only write a log line, `task.not_built`.
7. **Redis for dev and tests** is the official image 8.12.2 in the podman container
   `tenderscout-redis` on `127.0.0.1:6390` (`tools/dev-redis.sh`). It is pulled from the AWS mirror,
   because Docker Hub's download server did not answer. Tests use database 15 and empty it. Without
   `REDIS_URL`, dev uses this server for queue and locks; the web cache stays in memory.
8. **TLS.** Celery's Redis transport does not check certificates for a plain `rediss://` address, so
   the settings require the certificate and the host name.

## Consequences

- The crawler FRs call `run.progress()` after every page, also when nothing was found, and use
  `run.finish(RunStatus.HALTED, reason)` for a stop condition.
- **For FR-049:** run exactly one `beat` process and keep its schedule file on a volume. Redis needs
  `maxmemory-policy noeviction`, and Django's `cache.clear()` must never run on a server: it empties
  the Redis database that also holds the queue and the locks.
- Until FR-016, a night whose main run fails is not caught up.
