# ADR 0035: Cross-portal de-duplication

- Status: Accepted
- Date: 2026-12-16 (FR-014)

## Context

Blueprint §6.2.4: the same tender on PPIP and e-GP is one `tender` with two `tender_source` rows. Match
on the normalised reference plus procuring entity, or on title similarity ≥ 0.92 with the same closing
date. Some points are open:

- The similarity measure is not named.
- "Same closing date": a date or an instant? The two portals can state different hours.
- The title rule does not mention the procuring entity, but FR-014's test says similar titles from
  different entities stay separate.
- Which portal's values the shared tender keeps.
- PPIP and e-GP runs can record at the same time.

## Decision

1. **Where.** `portals/dedup.find_twin()` is called by `records.store_tender()` when a listed tender has
   no `tender_source` row of its own yet. It only looks at tenders that have a row from the other portal
   and none from this one. Two tenders on the same portal are never merged.
2. **Entity.** Both rules need the same `procuring_entity` row (found as before: PPIP's id, else the
   name upper-cased with spaces collapsed).
3. **Reference.** `tender_ref_normalised` (upper-case, no spaces or punctuation, the FR-080 function) is
   now written for every recorded tender. More than one candidate with the reference: no merge.
4. **Title.** Python's `difflib.SequenceMatcher` ratio on titles case-folded with punctuation and extra
   spaces removed. No new dependency. Only when both closing dates are known and fall on the same
   calendar day in Africa/Nairobi. The best score ≥ 0.92 wins; a tie is no merge.
5. **Values.** The portal that recorded the tender first keeps writing its columns. The other fills only
   empty ones, except `is_registration_call` and `CANCELLED`, which either portal sets.
6. **Lock.** `find_twin` takes `pg_advisory_xact_lock(14014, pe_id)` in the recording transaction, so two
   runs cannot both create the same tender.
7. **Log.** The `CRAWL` audit row of a merge has `merged: {with: <first portal>, by: reference|title}`.

## Consequence

- An entity whose name is spelt differently on the two portals is two entities, so its tenders are not
  merged. Entity matching across portals is not part of FR-014.
- Tenders recorded before FR-014 have no `tender_ref_normalised` until listed again, so they match by
  title only until then.
- A merge is not undone automatically. Linking EOI→RFP pairs and re-advertisements is §8.6, not this.
