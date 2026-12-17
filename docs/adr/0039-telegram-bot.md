# ADR 0039: Private Telegram bot and commands

- Status: Accepted
- Date: 2026-12-17 (FR-043; extends ADR 0050)

## Context

Blueprint §14.3 asks for a webhook, which needs a public HTTPS address. Staging is the owner's laptop, bound
to 127.0.0.1, and no server is chosen. Other open points:

- §14.4 wants every send recorded and no alert sent twice, but the Bot API has no idempotency key: after a
  timeout nobody knows whether a message arrived.
- A bot may upload 50 MB and fetch 20 MB per file. A message holds 4096 characters.
- About half of the commands in §14.3 belong to FRs that are not built.
- Files sent together reach the bot as separate messages.

## Decision

1. **Long polling stays.** No address or port is opened. Only one process may poll with a token.
   `TELEGRAM_WEBHOOK_SECRET` stays required by the settings, for the day a webhook replaces polling.
2. **Alerts** are sent by the task `notify.tender_telegram`, not by the bot process: a card with buttons, then
   the bundle's portal-documents ZIP in reply to it, or numbered ZIPs above 49 MB. An update says "What
   changed" and carries only the new documents. The draft and the requirement list come with the Pack button.
3. **Once.** Alerts use the same `notification` claim as the email (ADR 0038), with recipient `OWNER`, a role.
   A send with an unknown result becomes `UNKNOWN`: not sent again, and the owner is told.
4. **Waiting rows.** The bot also sends the `PENDING` Telegram rows that other parts leave (reminders, usage
   limits, a failed channel), with three retries. Answers to commands and build progress are not recorded.
5. **Commands of other FRs** answer "not built yet" with their FR (`LATER` in `telegram/commands.py`).
6. **Decisions** are stored as `OWNER`. A typed `/skip` needs its reason; the button does not. The reason is not
   copied to the audit log.
7. **`/intake <reference> [id:<Tender ID>]`**, then the files. Each file goes to FR-080's intake as it arrives.
   The reference is remembered for 30 minutes, in memory only. Files above 20 MB use the upload folder.
8. **Plain text**, without Telegram's markup: titles from the portals are untrusted.
9. **Progress** goes out every evening at 18:00 until every part is done (J.4), as long as the bot runs.

## Consequence

- Nothing queues the alert until the pipeline (FR-042).
- Once a server exists, a webhook needs a view that passes updates to the same `Bot`.
- After a restart of the bot, `/intake` must be given again.
- Topics, the pinned board and `/deadlines` come with FR-079 and FR-044.
