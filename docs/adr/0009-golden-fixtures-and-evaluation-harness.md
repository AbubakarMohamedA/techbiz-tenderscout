# ADR 0009: Golden fixtures and the evaluation harness

- Status: Accepted
- Date: 2026-12-15 (FR-075)

## Context

FR-075 turns the 21 tender analyses into test data and measures the bot against them (blueprint
§8.3.3, §19.1, §19.2; `tender/synthesis/BOT-REQUIREMENTS-DELTA.md` §7.2). The analyses quote
third-party documents that may not be in Git, hold contact details, use free names for
requirement types and 1,023 key names in `normalised`, and no person has checked them. The
extractor (FR-020) and the Claude client (FR-005) do not exist yet.

## Decision

1. **Place.** The code is `src/tenderscout/evaluation/` (Appendix A names no place), the data
   `tests/golden/`. `make evaluate` is the one command; `make golden-import` makes the fixtures
   again and refuses when a person has checked one. `jsonschema` is a new runtime dependency,
   because code in `src/` uses it.
2. **Contacts are removed.** On import, e-mail addresses, telephone numbers and titled personal
   names become `[contact removed]`. Nothing else in an analysis changes. The citation check
   applies the same removal to the source text, so citations with an address are still found.
3. **Sources stay outside Git.** `GOLDEN_SOURCE_DIR` (environment, or the git-ignored `local.mk`)
   names the folder. `sources.json` holds the SHA-256 of every cited text. If the folder is missing,
   the citation test **fails** and `make evaluate` says CITATIONS NOT CHECKED and exits with 1. Only
   `GOLDEN_SOURCE_DIR=none` skips the test, with that message; CI uses it, as it has no copy.
4. **Citations match exactly** after removing case, spacing and punctuation, on the page or one page
   before or after, and never inside a longer number. Nearly equal text does not count. The `NEAR`
   state belongs to FR-020.
5. **Numbers.** Every number in `normalised` is in the quoted words, or is listed with its value in
   `numbers_to_check.json`. The list has 1,528 entries: calculated values, item numbers, and values
   from elsewhere on the page. It is not an approval, it is work for the person who checks. A
   changed number is neither quoted nor listed, so it fails.
6. **Types.** Known types are those of §10.3 plus the delta's §3.3 list. Spelling variants are merged;
   a tender-securing declaration is separated from a tender security; any other name becomes
   `OTHER_<stage>` with its own name as label. The database and the extractor are not affected.
7. **Pass marks** are kept as marks and as score out of 100. A stored value is a score when the
   table has fewer marks than the value, or more than 100 marks; otherwise it is marks.
8. **Method.** `RFB` is not a method code in §9.7, so T03 loads as `OPEN`.
9. **Matching** uses stage, type and thresholds. Wording, code and lot only choose between
   candidates, except for `OTHER_` types, which need the same code or half the words in common. A
   missing threshold counts as wrong. Wrong thresholds are reported apart and are not recall.
10. **Held-back tenders.** `split.json` lists T03, T05, T10, T12, T14, T18 and T21. Loaders refuse them
    unless `include_held_back=True` is given, the report does not print their wording, and a
    `.ignore` file keeps them out of ripgrep searches. A5 needs 80% on all tenders **and** on the
    held-back ones (90% until the owner's decision of 16 December 2026).
11. **Go-live checks.** A check passes only if the target is met and nothing blocks it. Blockers are
    any fixture not checked by a person, a tender without an answer, and missing source texts. A2
    also needs the 200 labelled titles of §9.4, A31 at least 8 methods, and A13 the draft (FR-054).
12. **Answers** are read from recordings (`<folder>/<TID>.json`, default `data/golden-recordings`).
    `--live` is needed for anything else, and reports an error until FR-005 and FR-020 supply the
    live source.

## Consequences

- None of the four checks can pass today, and the command exits with 1. That is intended.
- With these 21 tenders the harness alone cannot pass A2, A13 or A31, whatever the bot answers.
- `.gitleaks.toml` allows two harmless shapes in the fixtures, for the generic key rule only:
  checklist names (`item_key`) and SHA-256 values. A planted key in a fixture is still found.
- Threshold names come from an alias table in `normalise.py`. FR-020 fixes the extractor's names and
  extends the table if needed. Keys outside it are treated as notes and are not compared.
- An extra threshold that the fixture does not have is not a mismatch; the number check on the
  answers catches invented numbers.
- The contact filter finds names only after a title (Mr., Dr.). A person who checks a fixture also
  looks for names without one.
