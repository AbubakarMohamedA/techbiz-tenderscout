# Golden fixtures: 21 analysed tenders

> **Held back: T03, T05, T10, T12, T14, T18, T21.** If you write or tune prompts, patterns,
> keywords or rules, do not open these folders, and do not search through them. They are the fair
> test (blueprint §8.3.3). The loaders refuse them unless you pass `include_held_back=True`, which
> only an evaluation may do. Use the other 14.

`make evaluate` checks the fixtures and measures the bot against them. Decisions: ADR 0009.

| File | What it is |
|---|---|
| `<TID>/expected.json` | The analysis of one tender, with contact details removed |
| `schema.json` | Its schema: the analysis schema plus `verified_by` and `verified_on` |
| `split.json` | Which tenders are held back |
| `sources.json` | SHA-256 of every cited source text. The texts are third-party documents and are **not in Git** |
| `recordings/<TID>.json` | The bot's answers, written by `make evaluate LIVE=1 TENDERS=...` (FR-020, ADR 0023) and measured by `make check`. Those of held-back tenders are for measuring only |
| `numbers_to_check.json` | Numbers in `normalised` that the quoted words do not state. `PAGE`: they are elsewhere on the cited page. `NOT_FOUND`: calculated, or wrong |

## Checking a fixture (blueprint §8.3.3)

**No fixture has been checked by a person yet**, so none can be used to pass A2, A5, A13 or A31.

Order: T21, T12, T08, T04, then T01, T02, T03, then the rest. Compare with the tender documents:
is a mandatory item missing, is a threshold wrong, is the pass mark right? Look at the tender's
entries in `numbers_to_check.json` as well.

`portal_category` is the category on the portal's list, never that of the document template. On 15
December 2026 it was looked up on the live portals for T06, T07, T09, T10, T11, T15, T16, T19 and T21:
none is Goods, as the analyses had guessed, and T06 is a request for proposals. Source:
`portal-samples/category-check/RESULTS.md`, next to the analyses (not in Git). FR-013 corrected these
fields; they must be corrected again after a new `make golden-import` (a test checks them).

Correct `expected.json` where needed, then fill in `verified_by` (role or staff ID, not a name) and
`verified_on` (`YYYY-MM-DD`). Only the person who checked may fill these in. After a correction,
`make evaluate` shows which entries of `numbers_to_check.json` to add or remove.

The classifier's A2 set (FR-017, ADR 0037) is `classifier_titles.json` here, made by a person: the
form of `tests/fixtures/classifier/titles.json`, at least 100 software and 100 other titles, and
`labelled_by` a role. It does not exist yet.

The verdict check A6 (FR-029, ADR 0027) is `verdicts.json` here, made by the Bid Manager: at least 20
live tenders, each with the verdict the bot gave and the one the Bid Manager gives. The form is in
`tests/eligibility/agreement.py`. It does not exist yet.

Every citation was found in its source. That proves the words are there. It does not prove that
they support the requirement, or that the list is complete.
