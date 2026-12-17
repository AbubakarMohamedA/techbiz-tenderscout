# ADR 0038: Per-tender email

- Status: Accepted
- Date: 2026-12-17 (FR-032)

## Context

Blueprint §14.4 and §14.5 say what the email holds and that nobody gets it twice. Some points are open:

- §14.1 names `aiosmtplib`. Our senders are Celery tasks, which are synchronous.
- §14.4 wants one email per (tender, pack version, channel, recipient, template), but §7 gives
  `notification` no column for the version and no unique constraint.
- No role in `config/settings.yaml` has an address yet (open decision D1), and no mailbox exists.
- SMTP cannot tell whether an email arrived when the connection or the worker dies in the middle.
- A single portal file can be larger than `EMAIL_MAX_MB`.
- Nothing calls the email yet: the pipeline is FR-042's.

## Decision

1. **Sending.** Django's own SMTP backend (`MAILERS`), in the task `notify.tender_email`. No new
   dependency. TLS is always on, except to a server on the same machine (127.0.0.1, ::1, localhost).
   Port 465 means TLS from the first byte, any other port STARTTLS.
2. **Who.** The roles of `settings.yaml`, by verdict. While no role has an address, `ALERT_EMAILS` gets
   everything; with the email channel on and nobody to send to, the app does not start. Whoever was told
   of a tender also gets its later versions, whatever the new verdict. Replies go to the Bid Manager.
3. **Once.** One message and one `notification` row per recipient. The version is in `payload`, and a row
   is claimed under a lock on the tender. `SENDING` becomes `SENT`, `PENDING` (tried again after 1, 5 and
   30 minutes) or `FAILED` after 4 attempts. A claim older than 15 minutes is `UNKNOWN`: it may have
   arrived, so it is **not sent again**, and the owner is told (`EMAIL_FAILED`, a Telegram row).
   The error kept is only its kind and code, because the server's words may hold an address.
4. **Parts.** "Part n of m", each a reply to part 1. The size is measured on the finished message, with
   1 MB = 1,000,000 bytes. A file too large for one email goes as `name.zip.001`, `.002` ..., which 7-Zip
   opens. A retry goes on after the last part that went; if the parts are cut differently by then, it
   starts again from part 1.
5. **Thread.** Message-IDs are made from tender, version and part, so a retry has the same ones. The first is
   kept in `tender_channel_ref.email_thread_message_id`.
6. **Updates** have the whole body with "What changed" on top, and carry only new documents and the draft.
   Whoever never had the tender gets the full email. The draft is left out when we cannot bid.
7. **Cancelled.** A short reply to everybody who was told. The ledger's own `UPDATED` and `CANCELLED` rows
   (ADR 0036) are read but stay `PENDING`, because Telegram (FR-043) reads them too.
8. **Nothing to build.** A line with its reason in the weekly digest (Monday), once per tender and recipient,
   to those who also get `NOT_ELIGIBLE` tenders.
9. **Staging** sends to Mailpit on 127.0.0.1 (`make mail`, web page on port 8025), which delivers
   nothing. Production's channels stay empty until there is a mailbox.

## Consequences

- FR-042 must queue `notify.tender_email` when a tender's pipeline finishes and when the ledger reports a
  cancellation. Until then nothing sends it. "Partial analysis" is FR-042's to mark.
- An interrupted email may be missing for one person. That is the price of never sending twice; the owner
  is told which tender.
- The other waiting alerts (portal halted, register dates, checklist changes) are not emailed: this FR is
  the tender email only. ADRs 0018 to 0020 and 0030 expected FR-032 or FR-043 to send them, so they are
  left for FR-043 and FR-047.
- FR-047 should also watch for rows that stay in `SENDING`: they are settled only when the same email is
  asked for again.
- The email shows our verdict, score and answers, and `notification` holds addresses: private data for
  FR-048.
- FR-034 fills gap types, owners and deadlines; FR-054 the draft; FR-063 the clarification letter.
