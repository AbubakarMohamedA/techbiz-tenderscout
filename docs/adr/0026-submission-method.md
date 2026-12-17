# ADR 0026: Submission method and the "How to submit" box

- Status: Accepted
- Date: 2026-12-17 (FR-022)

## Context

Blueprint §8.3.4 and §13.7 list what is recorded for e-GP, physical, email and mixed submissions,
and ask for a "How to submit" box in every tender email that warns when an entity's tender differs
from what it usually does. They do not say how the channel is found, what wins when the portal and
the documents disagree, where the record is kept for tenders outside training, how "usually" is
counted before the Submission Methods Report (FR-037) exists, or where e-GP's envelope names come
from. §5.4.2 puts "How-to-submit from standard notice fields" among what runs without Claude, and
sends only free-text instructions to Claude.

## Decision

1. **Rules, no Claude call.** `tenderscout.submission` finds the channel and the details with word
   rules (`rules.py`). Each value is cited with the document's own sentence, its document and its
   page, as for the method label (ADR 0024). Free text that no rule reads gives no value. The box
   then says "not stated: confirm in the tender documents", or "Confirm on e-GP" for a form name.
2. **Standard text is not read.** PPRA's instructions (`SourceKind.TEMPLATE`) describe sealed
   envelopes and copies even in e-GP documents, so they never decide the channel or a detail.
   Sentences about clarifications, particulars, complaints and the contract's notices clause are
   not about delivering the bid and do not count for the channel.
3. **Channel.** Strong document wording decides: "submitted online / on e-GP", "deposited in the
   tender box", "hand delivered", "shall not have the option of submitting electronically",
   "submitted by email". The portal decides when the documents are silent: an e-GP listing or an
   e-GP pack gives EGP, and PPIP's `submission_methods` code `written` gives PHYSICAL. PPRA's
   invitation says "delivered to the address below" even for e-GP tenders (T20), so that wording
   counts only for a tender that is not on e-GP.
4. **Documents win.** When e-GP lists the tender but the documents ask for physical delivery or
   email, the documents win and `Submission.note` quotes them.
5. **Mixed.** A hard copy asked for in addition to an online or email submission is its own part
   (`what = "hard copy"`). Two document channels make the tender MIXED. `tender.submission_method`
   stores `MIXED` (a fourth value next to §7's EGP, PHYSICAL, EMAIL). The parts are kept in the
   record.
6. **e-GP envelopes and forms** come from the pack (FR-071). The form name is the workbook's title
   (`document.form_title`) in e-GP's case. The envelope comes from the folder: "Bidding Form /
   Non-Financial ..." is *Non-Financial Forms*, "Bidding Form / Financial" is *Financial*, the names
   of e-GP's opening report. A form without a readable title is "Confirm on e-GP".
7. **Storing.** `record_submission(tender_id)` writes `tender.submission_method` and
   `submission_venue`. The whole record with its citations goes to a DECISION audit row
   (`details.decision = "submission"`), written only when it changed. It also goes to
   `training_record.submission` when the tender has a training record (§7). When nothing is found,
   what was stored stays. No migration was needed.
8. **Usual channel.** Until FR-037 builds the Submission Methods Report, an entity's usual channel
   is the one held by more than half of its last 20 tenders with a known channel, counted only if
   it has at least 3 (`USUAL_LAST`, `USUAL_MIN` in `store.py`). The warning names the counts:
   "Unusual for X: 5 of its last 6 tenders were submitted physically; this one is online on e-GP."
9. **The box.** `how_to_submit_box(tender_id)` gives the lines for the email (FR-032): the channel
   (saying "not on e-GP" for physical and email), the warning, the note, the deadline from
   `alert_dates()` (ADR 0016), then e-GP's envelopes and forms with the account reminder and "finish
   at least 24 hours early", or the delivery venue, copies, envelope rules, a ready-to-print label,
   soft copy, format rules and opening venue, or the email address and subject. A tender that wants
   envelopes "bearing only the tender number and title" gets a label with only those.

## Consequences

- Call `record_submission` after the documents are processed and again when they change (pipeline,
  FR-042). FR-032 renders `how_to_submit_box`. FR-054 builds the full checklist of §13.7 from the
  same record. FR-037 can replace the count of decision 8 with its report.
- On the 14 analysed build tenders the channel from the documents (and e-GP's pack, where there is
  one) matches the fixture for all 14 (`tests/submission/test_real_texts.py`). The held-back
  tenders were not used to make the rules, but while searching for the fixtures' `submission`
  section a few lines of T03's analysis were printed in this session. No rule was made from them.
- Tender security entry and the document fee (§13.7) are not part of this record: the security is
  in the tender fields and facts (FR-020, FR-072), and the fee is FR-061's.
- A new wording is a new rule in `rules.py` and a test in `tests/submission/`.
