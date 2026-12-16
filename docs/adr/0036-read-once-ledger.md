# ADR 0036: Read-once ledger and change detection

- Status: Accepted
- Date: 2026-12-16 (FR-015)

## Context

Blueprint §8.4: `processing_ledger` keeps one fingerprint per tender, "sha256 of closing_at + document
hashes + addenda ids + status". An unchanged tender is skipped completely. A changed one gets only its
new files, is re-evaluated as pack v(n+1), and gets an "UPDATED" notice that shows what changed. A
cancelled one gets one "CANCELLED" notice if it was notified before. Work starts soonest closing first.
Some points are open:

- A file's hash is known only after it is downloaded, but the skip must come before any download.
- The ledger row holds only the fingerprint, yet the notice must say what changed.
- e-GP's list shows no files and numbers neither notices nor files.
- A tender can be listed on both portals (ADR 0035). Each portal shows it differently.
- "Pack version" is not defined, and the per-tender pipeline and the senders do not exist yet.
- A file that fails to download must not be lost because the ledger already counts it as seen.
- No schema change is allowed on this track.

## Decision

1. **Where.** `tenderscout.portals.ledger`: `check()` before any download, then `done()` after the
   downloads. Both adapters call it for every tender that `wanted` (the classifier, FR-017) picks.
2. **Fingerprint.** It is built from what the portal's list shows: closing time in UTC, the portal's ids
   of the tender's files, the ids of its addenda, and `OPEN` or `CANCELLED`. These are sorted and
   hashed as canonical JSON with sha256. The portal's file id stands for the file's hash: a new or
   replaced file gets a new id. PPIP's `addenda[]` are now read, and their files are in
   `TenderStub.addendum_documents`, with `doc_type` `ADDENDUM`.
3. **e-GP.** The list row (without the tab's running `totalCount`) and the notice stand in for the
   files. So the notice of each wanted e-GP tender is opened every night: that is one page view and
   no download, because the notice PDF is not saved again while it is unchanged. The files are
   fetched only when the tender is new or changed.
4. **Snapshot.** The snapshot behind each fingerprint is kept per portal in an audit row (`DECISION`,
   entity `processing_ledger`, details: portal, seen, fingerprint, snapshot, changes, pack_version).
   Changes are worked out by comparing with the previous snapshot. `processing_ledger.fingerprint` is
   that snapshot's fingerprint, or a hash of both portals' fingerprints when the tender is on both.
5. **Both portals.** A tender already evaluated from one portal and seen on the other for the first time
   is `JOINED`. Its snapshot is recorded, but nothing is downloaded, processed or sent. Each portal is
   then compared only with its own previous snapshot.
6. **Pack version** = `processing_ledger.evaluations`: 1 when new, +1 for each change. The pipeline gets
   it with the verdict.
7. **Missing files.** `done()` records only the files that were actually obtained (`downloads.known`). A
   file that failed is therefore still "new" the next night and is asked for again. If it still fails,
   nothing is recorded, processed or sent.
8. **Messages.** UPDATED and CANCELLED go into `notification` as `PENDING`, the same status as the
   system alerts. `channel` and `recipient` are left empty (meaning "the team, on every channel") and
   `payload` = `{pack_version, portal, changes}`. Each is queued only once per tender and pack version
   (UPDATED) or once per tender (CANCELLED). The senders (FR-032, FR-043) fan them out, send UPDATED only
   when the re-evaluation is done (§5.4.1), and set `last_notified_pack_version`. CANCELLED is queued only
   when `last_notified_pack_version` is set. A tender cancelled before it was ever evaluated is ignored.
9. **Order.** PPIP: the list is read first, then the new or changed tenders are downloaded and handed on,
   soonest closing first (no date last). e-GP: files can only be clicked from the notice page, so they
   are fetched while the list is read; the hand-off to the pipeline is then soonest closing first.
10. **Pipeline.** `read_active(..., pipeline=)` takes the per-tender pipeline. Until FR-019 onwards exist,
    the default `ledger.not_built` only logs `task.not_built`.
11. **Older tenders on PPIP.** §6.2.2 stops the list at tenders published before the last success minus
    2 days, which would hide an addendum to any older tender. So the list is read on until every open
    tender in the ledger has been listed (`ledger.tracked`), and only then does the early stop apply.

## Consequence

- No migration and no new setting or dependency. The ledger's history lives in the audit log, which
  cannot be changed (ADR 0010).
- A PPIP file replaced under the same id is not seen as a change. The portal has not been seen doing
  this.
- Any edit to an e-GP notice counts as a change, even a cosmetic one. That is the same rule FR-011
  already uses to download the files again.
- Closed tenders leave the active lists, so they are no longer checked. "Closing date passed" needs no
  rule of its own here; the 03:30 job (§15.8) takes them over.
- A tracked PPIP tender that leaves the active list before its closing date makes each night read the
  whole list (16 pages in December 2026) until that date. Its cancellation is seen only if PPIP still
  lists it with `terminated`.
- e-GP shows cancellations only in its Terminated tab, which FR-012 reads. Until then no e-GP
  cancellation is found. FR-012 must pass the terminated tender through `check()`/`done()`.
- The ledger row is written just before the hand-off, so the pipeline (FR-019) must store its task
  durably at once; otherwise a crash in between would lose that evaluation.
- "⚠ CHANGED AFTER SUBMISSION" (FR-062) and the 13:00 midday check will build on `check()`/`done()`.
- While `wanted` is `nothing_yet` (until FR-017), no tender reaches the ledger.
