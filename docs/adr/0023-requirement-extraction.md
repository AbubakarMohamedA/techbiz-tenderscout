# ADR 0023: Requirement extraction with citations and validation

- Status: Accepted
- Date: 2026-12-16 (FR-020)

## Context

Blueprint §10.1–10.5 and §13.5 ask for requirements with their tender numbering, normalised values,
page and snippet, a snippet check at fuzzy ≥ 0.9 that keeps failing items as UNVERIFIED, and a
cheaper second pass for missed items. They do not say how Claude names the page of a chunk that holds
two pages, what happens to a figure the snippet does not state, when the passes run, what replaces a
requirement read before, or how `make evaluate LIVE=1` reaches the extractor. The 21 golden analyses
(ADR 0009) list mandatory items from the ITT clauses and forms as well as from the mandatory list
(T04: 32, T08: 26), and they are matched by stage, type and thresholds.

## Decision

1. **Code.** `src/tenderscout/extract/` (Appendix A): `gather`, `prompts`, `schema`, `validate`,
   `numbers`, `taxonomy`, `store`, `pipeline`. The package loads the pipeline on first use, so the
   taxonomy (moved here from `evaluation/normalise.py`, unchanged) can be imported without Django.
2. **One call, many times.** `advance(tender_id)` enqueues the EXTRACT pass, then the MISSED_ITEMS
   pass, then validates and saves, and returns WAITING, FAILED or DONE. The queue's input hash makes
   repeated calls free. A failed pass stays FAILED until `advance(..., retry=True)`: `queue.lookup()`
   (new, read-only) finds the rows without asking again. A failed missed-items pass does not stop the
   save; the audit row notes it. Who calls `advance` (after processing, and after each worker turn)
   is the per-tender pipeline, FR-042. So is `checklists.compare()`, which also writes the register.
3. **What is read.** Current documents only (`superseded_by` null). A chunk goes when its section
   title is one of §10.1's places, when its text has a word that states a requirement (shall, must,
   submit, certificate ...), or when it is among the 8 nearest to each of four queries, if the chunks
   were embedded. In practice almost every chunk of a tender document is read (T08: 121 of 127): the
   golden fixtures find mandatory items throughout the ITT and the forms. Files a person reviewed as a
   template are not sent; the `requirements` list of their reviewed result is checked and saved with
   confidence 1. The missed-items pass reads the evaluation, qualification and Data Sheet sections and
   is given the list found (code, type, first 100 characters). It uses `LLM_MODEL_CLASSIFY`.
4. **Places.** Claude gives the chunk id, the PDF page and a snippet. The page is checked first; if the
   snippet is not there, the chunk's other pages are tried and the page is corrected. When the chunk
   id is unknown, or the snippet is not in that chunk, it is looked for in every chunk sent (the
   first live run cited the right words on the wrong chunk). Nowhere: the item is kept, cites the
   first document sent and its `source_citation.match` is NOT_FOUND. `is_verified()` reads that. Page
   precision is that of the chunks (usually ±1 page), as for FR-072's quotes.
4a. **The stored words are the page's.** Once found (EXACT or NEAR), the snippet is replaced by the
   page's own words for the best-matching run of words (`documents.quotes.document_words`), with
   their case, punctuation and joined letters; only spacing is made single. Claude reads tables laid
   out in columns as sentences and leaves out the "Yes" of the next column; the stored quote is what a
   person (and `make evaluate`, which compares exactly) finds on the page. When a character makes the
   words hard to line up (½ is two words once compared), Claude's words are kept.
5. **Figures.** Values under keys that hold a figure (`*_kes`, count, years, days, pct, mark ...)
   become numbers ("KES 5M" → 5000000, "120 days" → 120). A number the snippet does not state, in
   figures or words, is listed in `normalised.unconfirmed` and the confidence drops to 0.59, which
   shows the item as "Needs human check" (§10.5). The item is not dropped.
6. **Types.** A type outside §10.3 and the added list is stored as the stage's OTHER_ type, with
   Claude's name in `normalised.type_label`. `code` "" is stored as null.
7. **Doubles.** Items with the same stage, type, code and snippet words are one (split tasks overlap);
   a verified one wins. The same requirement under two clause numbers is kept twice, as the analyses do.
8. **Saving.** Each save replaces the tender's requirements in one transaction. Eligibility matches
   made from the old rows are deleted (FR-029 makes them again); scoring criteria keep their row and
   lose the link. One audit row `EXTRACTION` / `requirement` names unverified items and unconfirmed
   numbers by code, never by the document's words.
9. **Not in the answer.** The §10.4 `tender_summary` is not asked: method, submission, dates, security
   and pass marks belong to FR-021, FR-022, FR-072 and FR-073.
10. **Live evaluation.** `make evaluate LIVE=1 TENDERS=T04,T08` builds a `tender` (`GOLDEN-<TID>`,
    CLOSED) from the source texts in the dev database, cuts chunks as FR-019 does, runs the queue in
    the same process in subscription mode and writes `tests/golden/recordings/<TID>.json`. The rows
    stay, so a second run with the same prompts calls Claude for nothing. A live run without TENDERS
    is refused, so all 21 tenders are never asked by accident. A recording gives no method or software
    label (null), which the A2 and A31 checks count as wrong.

11. **Tuning (16 Dec 2026, second session).** Tuned on T08 and T04 only. The first live run found
    72.4% of their mandatory items, and 82.6% of all items had a quote that `make evaluate` finds
    word for word. Decisions 4 and 4a raised the quotes to 92.6% on the same saved answers, with no
    new call. The misses were entries skipped in lettered lists, rules that make a tender ineligible
    without asking for a document, and a type used at another stage, so the prompt now asks for one item per
    list entry, for those rules, and allows a type from another stage's list. It also tells Claude
    not to join cells, columns or list entries in a snippet. Every rule is written for any tender:
    nothing names a tender or its wording.

11a. **Second tuning round (16 Dec 2026).** With the prompts of 11, recall on T04+T08 was 81.0%
    (47/58). The prompt now also asks for `within_years` as the named years, for the end date of a
    period counted from a stated date (`valid_until`, `not_before`), for every numbered sub-clause as
    its own item, and puts a rule that rejects a tender under MANDATORY even when it is about staff
    or the proposal's content. Recall: 82.7% (48/58; T04 26/32, T08 22/26).

12. **No credential in the tests.** With `CLAUDE_CODE_OAUTH_TOKEN_FILE` exported for the live run,
    the test settings read the real token, and `test_claude_is_off_in_tests_unless_a_test_turns_it_on`
    failed, as it should. `make check` now runs pytest without the four Claude credential variables
    (`env -u`); `make evaluate LIVE=1` and `make live` keep them.

13. **Blocked at 82.7%, not tuned further.** Of the 10 items not counted, 5 were found with the right
    clause and stage, but under a type that the verified fixtures do not give consistently: public
    officers are OTHER_MANDATORY in T04 (ITC6.4) and NO_PUBLIC_OFFICIALS in T08 (ITT-4.2); not being
    debarred is SELF_DECLARATION_NOT_DEBARRED in T04 (ITC22.2(l)) and OTHER_MANDATORY in T08 (QF-4,
    QF-8); a JV agreement is OTHER_MANDATORY in T08 (ITT-13.2). No rule written for any tender can
    meet both, and widening the FR-075 matcher or naming these types for these tenders would only
    move the measure. One more is a format difference: the bot gives `not_before`
    `2026-06-17+03:00` as §10.5 asks, the fixture `2026-06-17`, and the matcher compares the text.
    The real misses are T08 ITT-4.11, T04 ITC18.5 and two `valid_until` dates not worked out. Even
    with all four, the build tenders reach about 88%. So T12 and T21 were **not** measured: their one
    measurement waits for the finished prompts. A person needs to settle the types of those items in
    the fixtures (or say that any specific type may answer an expected OTHER_ item of the same clause)
    and decide whether the matcher should compare dates by day.
14. **Pages within a chunk.** A quote is checked against the chunks that touch its page, and chunk
    text does not keep each line's page, so a page inside a chunk of three or more pages is Claude's
    guess. In T04 and T08, 9 of 290 recorded items are unverified for `make evaluate`: 5 cite a
    page 2 away from the words (it accepts ±1), and 4 quote words the source text does not hold
    word for word (a form-field template, table columns). Storing each line's page belongs to the
    chunks (FR-019).

15. **Terms of Reference and scope (owner's decision, 16 Dec 2026, 19:00).** The held-back run
    showed one weakness: requirements stated in a Terms of Reference were missed. They had reached
    the extraction, but were taken as TECHNICAL descriptions of the work, and the missed-items pass
    never saw them. Now a chunk is a *scope* chunk when its section title names a Terms of
    Reference, a scope of work, services, assignment or supply, a schedule or statement of
    requirements, technical specifications, or the requirements of the consultant (contractor,
    supplier, bidder ...), or when it belongs to a document whose title says so (file names have
    their `_` and `-` read as spaces; `TOR` counts in capitals as a word of its own, so not in
    MONITORING). Scope chunks always go to the extraction, whatever their words, and to the
    missed-items pass. The prompt says that a sentence there in which the tenderer "must",
    "shall", "is required" to, "should provide", "should have" or "should demonstrate" something
    is a requirement, that such a numbered list is gone through to its last entry, and that such
    an item is MANDATORY unless the criteria give it marks. The missed-items question names those
    sections too. The rules are general: no tender, and no held-back wording, is named.
    **T12 and T21 were tuned against after their first measurement**: from here on they are no
    longer an unseen test, and A5's held-back figure only shows that the fix carried over to them.
    One tuning round was enough (each pair asked as its own command): T04 24/32, T08 24/26, T12
    21/25 (all 7 Terms of Reference items found), T21 25/30; all four 94/113 (83.1%), the T12+T21
    pair 46/55 (83.6%). Citations held: 97.0% of items with a quote `make evaluate` finds (96.9%
    before), and 47 figures without a source in the quote (71 before). T04 moved from 26 to 24
    between runs with prompts that changed only for scope sections: run-to-run variation of a
    point or two per tender is to be expected.

## Consequences

- Without `CLAUDE_CODE_OAUTH_TOKEN_FILE` nothing can be recorded, the A5 test has no answers and
  FR-020 cannot be DONE. On 16 Dec 2026 the file was not available to the first build session; the
  second session had it.
- The fixtures do not always agree with the taxonomy the prompt gives (a debarment condition is
  SELF_DECLARATION_NOT_DEBARRED in one, OTHER_MANDATORY in another; computed dates such as
  `valid_until` are expected though the text does not state them). The measure was not changed:
  these count as misses or wrong thresholds.
- Recordings of the held-back tenders T12 and T21 are listed in `tests/golden/.ignore`; read them only
  to measure, never to tune.
- Reading nearly every chunk costs about 140,000 estimated input tokens for T08 (3 tasks) and 93,000
  for T04 (2 tasks). Light mode (FR-042) is where this is cut.
- A short snippet that leaves out a figure makes a correct item "Needs human check". The prompt asks
  for the figures in the snippet.
- Held-back result (16 Dec 2026, measured once with the prompts tuned on T04 and T08): T12 14/25
  (56%), T21 24/30 (80%), together 69.1%, below the 80% target; all four 76.1%. The tuning on two
  tenders does not carry over to T12, whose Terms of Reference items were mostly missed. The prompts
  were not changed after seeing this. FR-020 was BLOCKED until the owner decided what comes next:
  the Terms of Reference fix of §15, after which all four reach 83.1% and T12+T21 83.6%.
  T21 was asked on its own after the run for T12 and T21 was stopped by the session's time limit
  before T21's answer was written; each held-back tender was answered once.
