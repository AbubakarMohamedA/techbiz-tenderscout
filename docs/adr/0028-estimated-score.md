# ADR 0028: Estimated Score and "Best chances"

- Status: Accepted
- Date: 2026-12-17 (FR-030)

## Context

Blueprint §11.9.1 gives four steps: mandatory gate, technical score from the tender's own table, share of
requirements met where there is no table, and the financial stage, which is not estimated. §11.9.2 ranks
the open tenders. Open points: e-GP's workbook has the points of a criterion only in its words (ADR 0017);
nothing says what to do with points that cannot be read; and §11.9.1 shows one score while a tender can
have lots, components and minimums per criterion (FR-073).

## Decision

1. **Rules, no Claude** (`tenderscout.eligibility`). `estimate(tender_id)` also makes the verdict
   (`assess`), and stores one `tender_score` row per lot. The same score again stores nothing.
2. **Points** come from `evaluation_criterion.bands`, else from the criterion's words, and only when the
   whole scale is understood. Otherwise the criterion is WAITING, "mark them by hand": a wrong certain
   point is worse than a missing one.
3. **Certain, assumed, waiting.** The topic of a criterion is read from the linked requirement's type, else
   from its first words. Evaluators judge methodology, plans, training and demos: assumed. What the
   system must do is assumed too, until FR-051 can compare it. A criterion without published steps is all
   or nothing when it states a threshold. "Evidence of similar projects, 10 marks" states none, so meeting
   it is assumed, not certain. `is_objective` of the table goes before all this.
4. **The gate.** Any NOT_MET is FAIL. UNKNOWN and PARTIAL (a security to arrange, a paper to renew) are
   NOT_CONFIRMED, and so is a tender without mandatory requirements. The AGPO reservation counts. A gate
   is *fixable* when nothing is unknown and no gap is hard; the days it takes are stored.
5. **Pass marks.** `scoring.check_bid` compares the marks with every minimum: total, component and
   criterion. One below its minimum means "would not pass", whatever the total. Without a stated pass mark
   nothing is called a pass. A score just under the pass mark is not rounded up to it.
6. **No scoring table.** Scored requirements (FR-020) are used as a table, with a note. If the tender has a
   pass mark or a technical weight but no table was read, there is no score: a share of requirements would
   mislead. `TYPICAL_SCHEME` waits for the Scoring Guide (§11.9.3, FR-038). Only a tender with no
   sign of points gets the yes/no share.
7. **Assumed share.** `estimated_score.score_subjective_assumed_pct`, or the Bid Manager's own for one
   tender (`set_assumed_share`). It is kept in `breakdown` with the role that set it, and audited.
8. **Best chances.** `best_chances()` lists PASS tenders by score, then those whose gaps can be closed
   before the closing date as it is now. Equal scores: the earlier closing first. A tender in lots is
   listed once, with its best lot. Tenders that would miss the pass mark stay listed, with `passes` False.
9. **`fit_score` stays empty**, which corrects ADR 0027 point 1. It needs buildable gaps and portfolio
   similarity (FR-051) and entity history (§15), and is only an internal tie-break (§11.3).

## Consequences

- Call `estimate` in place of `assess` in the pipeline (FR-042). FR-032, FR-043 and FR-044 show the result:
  `Estimate.as_text()` is plain text and quotes the tender, so escape it before use in HTML.
- The text says why each point is missed and which answer is waited for. It does not yet propose one staff
  profile over another ("propose ARCH-1, +3"); the e-mail (FR-032) words "How to raise it" from these lines.
- Many points wait until the register, the staff profiles and the portfolio are filled in, so early scores
  are low. They are too low rather than too high.
- A project counts when its date, value and papers fit. Whether it is similar enough is for a person, and
  the reason says so.
- `breakdown` holds our status on each criterion, though never our figures, so FR-048 must cover
  `tender_score` when it encrypts the register.
