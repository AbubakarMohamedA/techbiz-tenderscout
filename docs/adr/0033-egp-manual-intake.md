# ADR 0033: e-GP manual intake

- Status: Accepted
- Date: 2026-12-16 (FR-080)

## Context

When the e-GP adapter is off, a person downloads a tender's files and gives them to the bot with the
tender reference (blueprint §3.1.1). The bot records portal `egp`, source `manual` and who supplied the
files. The blueprint does not say what the upload folder looks like, how such a tender is found again,
or what happens when the adapter later sees it. `tender_source` has no source column, and its key is
the portal's numeric Tender ID, which the person may not give.

## Decision

1. **One service.** `portals.egp.manual.take_in(Intake(...), store)` does the work. The upload folder
   calls it now and the Telegram command (FR-043) later. It works whether `EGP_ENABLED` is on or off,
   and opens no web page.
2. **Upload folder.** One folder per tender, with the files and an `intake.txt` of `name: value` lines:
   `reference` and `supplied_by`, and optionally `egp_tender_id` and `title`. A reference holds
   slashes, so it cannot be a folder name. `manage.py egp_intake <folder>` reads it when a person
   starts it. There is no schedule and no new setting: a timer could read a half-copied folder.
   Folders then move to `done/` or `refused/`, with a note beside them giving the result or the reason.
3. **The mark.** `tender_source.raw_json` holds `source: "manual"` and `manual`: every intake (when,
   who, the files' SHA-256) and when the adapter first saw the tender. `by_hand.manual_mark(tender_id)`
   returns it for the email (FR-032) and the Board (FR-044); `None` means not added by hand.
4. **Who.** A role or short handle: 2 to 32 letters, digits, `-` or `_`, starting with a letter. That
   refuses e-mail addresses, phone numbers and names with a space.
5. **Finding the tender again.** By Tender ID if given, else by the normalised reference (§6.2.4). A
   Tender ID recorded with another reference is refused, and so is a reference that several e-GP
   tenders share. Without a Tender ID, `portal_key` is `ref:<normalised reference>` until it is known.
6. **When the adapter sees it later.** `store_tender` finds the row by Tender ID, or takes over a `ref:`
   row with the same reference and gives it the Tender ID. The portal's record and title replace the
   typed ones. The mark and its history stay, and the audit row says `manual_mark: kept`.
7. **Untrusted files.** One intake has the limits of one archive (§6.3): 200 MB together and 500 files,
   measured before reading. Empty files, links and sub-folders are refused. Files are stored as they
   are; the document processor (FR-019) finds their type and unpacks them. `doc_type` stays empty
   because nobody has read the file yet.

## Consequences

- No migration. If a source column is ever added, the mark can be moved there from `raw_json`.
- Any other code that writes `tender_source.raw_json` for e-GP must use `by_hand.with_mark`, as
  `store_tender` does, or the mark is lost.
- Two procuring entities can use the same reference. If one tender was given by reference only and the
  adapter then finds the other entity's tender first, the files end up with the wrong tender. Giving
  the Tender ID avoids this, so the README asks for it.
- If storage fails half-way, the database is rolled back and the folder stays for the next try. Files
  already uploaded then stay in object storage without a row.
- Until FR-019 exists, an intake ends with a `tender` and its `document` rows, as for downloaded files.
