# ADR 0034: Category gate

- Status: Accepted
- Date: 2026-12-16 (FR-013)

## Context

FR-013 decides which listed tenders go on (blueprint §9.0, detection of §9.5). Some points are open:

- Both portals number their categories 1 to 4, but **3 and 4 are swapped**: e-GP's 3 is Consultancy
  and 4 Non Consultancy; PPIP's 3 is Non Consultancy and 4 Consultancy.
- e-GP's list gives a category name only. The page also loads a lookup of names and IDs.
- "Clearly not software" is not defined. e-GP's item description (`reqBrief`) is on the notice only.
- The classifier (FR-017) does not exist yet, so nothing says which tenders need their documents.
- ADR 0031: earlier nights only read PPIP's list. Paging back to the last of them would skip
  tenders that were never recorded.

## Decision

1. **By ID, per portal.** `portals/gate.py` holds each portal's IDs. PPIP's ID is in the tender's JSON.
   For e-GP the row's name is looked up in `get-master-procurementtype`, which the page loads with the
   list. That call is retried like the list. If its shape is unknown, the run is HALTED: without it no
   tender can be judged.
2. **Unknown category.** The tender is judged by its words, like Goods. A name missing from e-GP's lookup
   also raises the drift alert.
3. **Words.** `config/keywords.yaml` decides, on title and description, as whole words; hyphens, dashes,
   slashes and spaces count as the same. Excluded phrases are taken out first. If an include term is
   left, the tender may be software. If none is left but a phrase was excluded, it is clearly not
   software. If neither list matches, it is unclear.
4. **Notices on e-GP.** Only Goods that the list leaves unclear have their notice opened, before any
   download. Still unclear: kept. If the notice does not open, the tender is kept as listed. Works and
   clear Goods are judged by the list, because opening every notice would load the portal for nothing.
   A registration call that only the notice of a Works tender mentions is therefore not seen.
5. **Registration calls** are looked for first, in every category, and set
   `tender.is_registration_call`.
6. **The log.** Each drop is one `DECISION` row in the audit log: entity `listed_tender`, id
   `<portal>:<key>`, with category, ID, reason, title and run. It is written again only when the category,
   title, description or our keywords change. Until then the notice is not opened again either.
7. **Tenders we already have** are not dropped later, for example one that a person supplied (FR-080) or
   one whose title changed. Their dates must stay up to date.
8. **What the night does now.** The main run records every tender the gate keeps, on both portals, and
   downloads nothing. `wanted` now means "gets its documents" and waits for FR-017. A notice read by the
   gate is kept in `raw_json`, and reading the list again does not erase it.
9. **First recording run.** `last_success` counts only successful runs with `tenders_new` above 0. A run
   that only read the list never has that, so the first recording run reads every page. This needs no
   schema change. After a night with nothing new, the next one reads back a little further.

## Consequences

- The keyword lists are short, so many Goods are unclear and are kept (pipes, laptops). FR-017 has to
  filter them. Adding exclude terms makes the gate stricter.
- e-GP's first recording night opens the notice of every unclear Goods tender, at three paced actions
  each. If the two recorded list pages are typical (4 of 20 tenders), that is about 200 notices and
  roughly an hour. Later nights open only new ones. This has not been tried on the real portal.
- After a keyword change, e-GP's dropped tenders are judged and logged again. PPIP's are not, unless
  they are still within the two days that each run reads again.
- A tender that the gate read and FR-017 then wants has its notice opened a second time.
- The sample has no real Goods tender for software, so those tests use made-up examples.
