# ADR 0050: First part of the Telegram bot, ahead of FR-043

**Status:** Accepted · **Date:** 16 December 2026 · **Requirement:** FR-043 (first part), §14.3, Appendix J.4

## Context
The owner asked for the Telegram bot now, to follow the build in it. FR-043 waits for FR-026, FR-028 and FR-031.
Blueprint §14.3 uses a webhook, which needs a public HTTPS address; there is no staging server yet.

## Decision
1. Build only `/buildprogress`, `/help` and a message for each finished FR. FR-043 stays TODO and extends this package.
2. Ask Telegram for messages (`getUpdates`) instead of a webhook. No port is opened.
3. Only `TELEGRAM_OWNER_USER_ID` in a private chat gets an answer. Others are ignored and logged without their ID or
   text; the bot leaves groups.
4. The Bot API is called with urllib3, already a runtime package. The token is in the URL, so errors carry a status only.

## Consequence
FR-043 decides on the webhook once a server exists, and must record alerts in `notification` (§14.4): these
progress messages are not recorded there. One process at a time may poll with the same token.
