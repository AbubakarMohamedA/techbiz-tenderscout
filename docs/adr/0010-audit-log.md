# ADR 0010: Audit log: one writer, append-only in the application

- Status: Accepted
- Date: 2026-12-15 (FR-004)

## Context

Blueprint §16 wants every crawl, download, extraction, decision and message in `audit_log`, kept for
2 years; §12.3 wants old → new for every Compliance Register change. The table (§7) has only `at`,
`actor`, `action`, `entity`, `entity_id` and `details`, all optional. The blueprint does not say how a
tender's rows are found when the entity is a document or a message, what the action names are, or how
strongly rows are protected.

## Decision

1. **One writer.** `tenderscout.audit.record()` writes one row per call and refuses a blank actor,
   entity or entity ID. Actions: `CRAWL`, `DOWNLOAD`, `EXTRACTION`, `DECISION`, `REGISTER_CHANGE`,
   `MESSAGE`. Later FRs call it from the code that does the action, and add an action if they need one.
   The actor is `SYSTEM` when the bot acts by itself.
2. **Explicit calls, not signals.** A model signal does not know who acted, and misses bulk changes.
3. **Same transaction.** The row is saved or rolled back with the change it describes. Things that
   happened outside the database (a page read, a message sent) are recorded outside any transaction
   that may roll back.
4. **Register changes** go through `save_register_row()`, which saves the row and records
   `{"changes": {column: {"old", "new"}}}` for the changed columns only. Old values are read from the
   database under a lock. `updated_by` and `updated_at` are left out: the audit row has both. Saving
   without a change writes no audit row. Decimals are stored as text, so figures stay exact.
5. **Tender history.** `tender_history(id)` returns rows whose entity is the tender, or whose
   `details.tender_id` is it, by `at` then `id`. There is no extra column or index, as §7 has none.
6. **Append-only** in the model and its queryset: update, delete, `bulk_update` and upserts raise
   `AppendOnlyError`, and `save()` only inserts. The model is not in the admin. There is no database
   trigger: the FR asks for the application layer, and the 2-year clean-up must stay possible.

## Consequences

- Someone with the database password, and Django's private underscore methods, can still change rows.
- Nothing deletes old rows yet. No FR in the register covers removal after 2 years; none is due before
  December 2028.
- **For FR-048:** §16 wants the Compliance Register, staff profiles and registration tracker encrypted
  at application level. Their old and new values are copied into `audit_log.details` in plain JSON, so
  FR-048 must encrypt them there too, or the register can be read from its audit rows.
- `tender_history()` scans the table. If that becomes slow, add an index by migration.
