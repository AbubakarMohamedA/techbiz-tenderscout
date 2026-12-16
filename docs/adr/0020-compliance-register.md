# ADR 0020: Compliance Register

- Status: Accepted
- Date: 2026-12-16 (FR-026)

## Context

Blueprint §12.3 describes a register that keeps a status only (true/false, a date, a few figures), is
changed with `/comply`, is audited, never reaches Git, and warns 30, 14 and 3 days before a date. The
table `compliance_item` exists (FR-002), and the catalogue and checklists already add rows to it. The
Telegram bot (FR-043), the dashboard (FR-046) and encryption (FR-048) are not built. The blueprint
does not say what an unknown key does with the value typed after it, which dates mean "issued", which
undated items are prompted, or how a check that missed a night behaves.

## Decision

1. **One function.** `tenderscout.compliance.comply(text, actor=...)` takes the whole message and
   returns the reply. FR-043 checks the sender and passes the text in. `actor` is a role, never a name.
2. **A command replaces the whole status.** What is not typed is emptied, so an old date cannot stay
   on a renewed item. The reply shows the line before and after. `unknown` takes an answer back.
3. **Unknown keys.** The 19 items of §12.3 are always there. Any other key that is not in the register
   is added with `held = null` and the typed value is **not** stored: the reply names the nearest
   known key and asks to send the answer again. A typing mistake therefore never looks like an answer.
4. **Dates.** A date is the valid-until date, except for CR12, where it is the issue date. A CR12 runs
   out 6 months after it was issued. It gets the same alerts, worded as "request a fresh copy".
   Dates go only with `true`. For a figure, the years go in the text: `45000000 "2023 to 2025"`.
5. **Text** is at most 120 characters. An e-mail address, a telephone number or a run of 6 digits
   (ID, PIN and certificate numbers) is refused. A name cannot be recognised and is not caught.
6. **Expiry alerts** run in the 23:30 job. The days are `reminders.register_days_before` in
   `config/settings.yaml`. Each step is told once per item and date. After missed nights only the
   nearest step is told. Nothing is sent after the date; the list then shows `EXPIRED`.
7. **Monthly prompt** for items that are held, have no date, and whose date §12.3 says is tracked. All
   items of a night are one message, and an item is asked about once per calendar month.
   `EGP_SUPPLIER_REG` ("check yearly") is asked about when its answer is a year old. Items outside the
   table of §12.3 are not prompted, because nobody has said that they run out.
8. **Pursued tenders.** When an open tender whose newest decision is PURSUE closes after a held item
   runs out, it is told once per tender, item and pair of dates: at once when the register changes, and
   in the nightly check. Every dated item counts, as §12.3 says; whether the tender asks for the item is
   FR-029's question. **For FR-043:** call `check_pursued_tenders()` after recording PURSUE.
9. **Messages** are PENDING `notification` rows for the owner (Telegram) and the Compliance Officer
   (e-mail), as for the catalogue.
10. **Never in Git.** gitleaks has a rule on the file name `compliance_status*` alone, and
    `tools/check-config-guards.sh` (part of `make check`) refuses such a tracked file.
11. **Seed file.** `manage.py compliance_register import compliance_status.yaml --by <role>` loads all
    lines or none, through the same parser, and then deletes the file.

## Consequences

- **The register is not encrypted yet.** §12.3 and the summary of FR-026 want application-level
  encryption. Its test ("Encrypted columns are not readable in the database without the key") and the
  key handling belong to FR-048, which has to cover `compliance_item`, its old and new values in
  `audit_log.details` (ADR 0010), and the dates in `notification.payload` of the messages above. Do not
  enter real values on a server before FR-048 is done.
- No message leaves the bot until FR-043 and FR-032 send the PENDING rows.
- A mistyped new key stays in the register as unknown; there is no command to remove it.
- `tests/compliance/test_private.py` lists the kinds of stored objects. Whoever adds one has to change
  that list, and so has to think about go-live check A23.
