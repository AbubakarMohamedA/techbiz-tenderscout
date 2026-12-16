# ADR 0016: Facts with sources, conflicts and questions

- Status: Accepted
- Date: 2026-12-16 (FR-072)

## Context

Blueprint §7.1 gives the tables `tender_fact`, `source_citation` and `open_question`, the order of the
sources, and "alerts use the earliest date until a person confirms". It does not say who reads the
values, what a second reading does to the first, how an addendum ends a person's choice, or
where NEEDS_REVIEW is stored. Two passages disagree on the method: §7.1 puts the portal field above the
documents, §9.7.2 says the documents win.

## Decision

1. **No reader here.** `tenderscout.facts.save_facts()` takes observations (key, source, value, the
   tender's own words, quote). The portal adapters (FR-009, FR-011), the extractor (FR-020) and the method
   FR (FR-021) supply them. `source_kind()` gives the source of a passage from its document, section
   and page.
2. **Chosen is not the alert date.** The order of §7.1 chooses the fact, and `tender.closing_at` is its
   copy: 23 December for T17. The board and reminders call `deadlines()` and `alert_dates()`, which give
   17 December until a person confirms.
3. **Order.** Facts that §7.1 gives no order for use the order for dates. Sources it does not name rank
   below those it does, and template text is always last. A value beats "not applicable" and every gap.
   A value whose quote is not found on its page is kept and counts in conflicts, but ranks last.
4. **Addenda** replace every earlier value, which stays stored. Of several addenda, those that arrived
   on the last day count; if they disagree, that is a conflict. An addendum whose quote is not found
   replaces nothing.
5. **Reading again.** What a source now says replaces what it said before, per source, document, key
   and lot; the audit row keeps the old value. The same reading writes nothing.
6. **A person's choice** (`confirm()`) stays until an addendum fact is added that was not there when the
   person chose and that says something else. A change on the portal does not end it.
7. **Method.** The fact follows §7.1, the later text and the one that lists this fact. Any disagreement
   is a conflict shown with both sources. The label in `tender.method_code` is FR-021's, which
   applies §9.7.2.
8. **States** come from the tender's own words. If they are no value, a number the reader gave is
   ignored. Words with a digit in them are always a value. "N/A" is no answer for a closing date.
9. **Dates** are ISO 8601, Kenyan time if no zone is given. A day without a time agrees with any time
   on that day, and counts from 00:00.
10. **Computed dates** are stored as `{"value": ..., "rule": ...}`. The bot computes one itself:
    `bid_validity_until`, from the chosen closing date and the validity in days.
11. **No closing date:** an `eligibility_assessment` row with verdict NEEDS_REVIEW and `model_version`
    `rule:date-missing`. It is removed when a date is found. The board lists such tenders last.
12. **Questions** are rewritten after every change. They are `ANSWERED` when they no longer stand. A
    person's `ASKED` or `DROPPED` is kept while the text is the same. Nothing is sent.
13. **Quotes** are looked up in the stored chunks that touch the page: EXACT, NEAR (ratio 0.9 or more,
    with the same digits) or NOT_FOUND.

## Consequences

- Code that warns about a deadline and reads `tender.closing_at` is wrong when sources disagree.
- FR-029 must keep NEEDS_REVIEW for a tender without a closing date when it adds its own assessment.
- A document must be processed (FR-019) before its facts are saved, or its quotes are NOT_FOUND.
- A chunk can span pages, so a quote from a neighbouring page can count as found.
- A change on the portal after an addendum does not beat the addendum and raises no question. The change
  detection of FR-015 has to report it.
- `confirm()` chooses among stored values. A person cannot yet type in a date that no source gives.
- Our tests use T05 and T14, which are held back from prompt and rule work, because FR-072 names them.
  Their analyses and parts of their texts were read in this session, as cases; no rule was made from them.
  Whoever measures the bot on those two should know that.
