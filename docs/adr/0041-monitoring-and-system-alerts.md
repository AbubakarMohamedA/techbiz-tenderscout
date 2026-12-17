# ADR 0041: Monitoring and system alerts

- Status: Accepted
- Date: 2026-12-17 (FR-047)

## Context

Blueprint §17.1 lists twelve metrics and §17.2 nine alerts, for the owner on Telegram and the System Admin by email.
Open points:

- The bot runs as several processes (workers, Beat, web, Telegram bot), so counters in memory would need a port
  each or shared files, and would start at 0 after a restart.
- "Fires once" is not defined, and PPIP is read every hour (ADR 0051).
- The portal alerts waited for an email sender; the Claude alerts had no email copy.
- Sentry's defaults send variables, requests and, with its Anthropic integration, prompts.

## Decision

1. **Metrics are counted in the database at each scrape.** `manage.py metrics` is one process that answers on
   `127.0.0.1:9464/metrics`, never on another address. `queue_depth` comes from Redis. The web app has no metrics URL,
   so the reverse proxy cannot publish one. `stage` is the kind of Claude task. `crawl_errors_total` has the types
   `page`, `run_failed` and `run_halted`. `notifications_sent_total` counts SENT, FAILED and UNKNOWN only.
2. **Alerts are rows in `notification`,** one for the owner and one for the role `SYSTEM_ADMIN`
   (`monitoring.alerts.raise_alert`). Beat starts `monitoring.check` every five minutes: it looks for what no job
   notices by itself, then sends the emails. The Telegram bot sends the owner's row, as before.
3. **Once means:**

   | Alert | Told once per |
   |---|---|
   | Portal halted | portal and reason in 24 hours |
   | Schema drift | portal in 24 hours |
   | Run missed (26 hours) | outage, until a run succeeds |
   | Zero new tenders | portal and working day, after 07:00 the next morning |
   | Extraction failure rate | day, 07:00 to 07:00 |
   | Notification failures | channel and day, and each message once |
   | LLM budget | day, also when no task waits |
   | LLM usage limit | pause (ADR 0012), then "Resumed" |
   | Telegram topics | day |

4. **A document counts once a day,** by its last reading. Files of a type the bot cannot read count as failures.
5. **Zero new tenders** needs at least one successful run; without one it is "Run missed". Working days are those of
   the Deadline Board (ADR 0040).
6. **Telegram topics:** the alert is ready (`topics_failed()`), but the self-test that calls it is FR-079's.
7. **Receivers:** the role `SYSTEM_ADMIN` in `config/settings.yaml`, else `ALERT_EMAILS`, else the team. A role that
   hears of no tenders does not count as a receiver of tender emails.
8. **Sentry** is off without `SENTRY_DSN`. Only seven named integrations are on, without tracing or logs, and each
   event is rebuilt from an allow-list: class and place of the error, the fixed event name and the log fields that
   `common.logging` allows. The messages of exceptions are left out.
9. **Structured logs** exist since FR-001 (`common.logging`); `count` joins the allowed fields.

## Consequence

- One more process to run (FR-049 puts it in the stack; Prometheus must share its network address).
- The checks need Beat and the worker of the default queue. If one of them, Redis or PostgreSQL is down, no alert is
  raised. Prometheus sees PostgreSQL's failure as a failed scrape; an outside watch is open for FR-049.
- The default queue needs a worker that does not also crawl: behind a long crawl the checks would wait.
- The metrics need no write in the hot path, but each scrape reads whole tables. At one scrape a minute and this
  volume that is fine; look again when `audit_log` holds millions of rows.
- With a revoked Telegram token the owner's row waits and is not counted as a failed try (ADR 0039). The tender
  alerts do fail then, and the System Admin is told by email.
