# ADR 0024: Procurement method identification and labels

- Status: Accepted
- Date: 2026-12-16 (FR-021)

## Context

Blueprint §9.7.2 gives three steps: map the portal's method field with `config/methods.yaml`, read
the notice and documents ("two-stage", "shortlisted firms", "notice of intention to use
single-source", ...), "Claude confirms with a citation", and the documents win when they disagree,
"and the email says so". It does not say which parts of the documents are read, how several
readings are weighed, where the note is kept, or what happens when nothing is found. §5.4.2 lists
the method among what runs without Claude in `light` mode. ADR 0016 §7 leaves `tender.method_code`
to this FR.

## Decision

1. **Rules, no Claude call.** `tenderscout.methods` finds the method with word rules (`cues.py`),
   and the citation is the document's own sentence, with its document and page. A quote taken from
   the stored text cannot be wrong about its place, so Claude adds nothing to the citation, and the
   label stays available in `off` mode (§5.4.2). A pattern that is missing is added to the rules.
2. **Three tiers of wording.** Wording that says more than the field (the §9.7.2 list, and the
   names of the rarer methods: e-auction, design competition, competitive negotiations) beats a
   method's name ("Request for Quotation", the e-GP cover's "Procurement Method:" line), which beats
   open-tender wording. Within a tier, the stronger source of §7.1's method order wins, then the
   more specific rule. "Shortlisted firms" is an RFP, ahead of "expression of interest".
3. **Open-tender wording never overrides the field.** PPRA's invitation template says "open
   competitive method" even in RFQ documents (T15), so that phrase is not read at all, and "open
   tender" only decides when there is no mapped field.
4. **Where it reads.** Addenda, the portal notice, the e-GP cover, the tender data sheet and the
   invitation on any page; other tender-document parts on pages 1 to 3 only. Template text (PPRA
   files, instructions, general conditions), terms of reference, scoring forms and contract
   conditions are not read: "framework" or "two stages" there describes the work, not the method.
5. **Disagreement.** When a document cue of the first two tiers names another method than the
   mapped field, the documents win and `MethodDecision.note` names the portal value, the place and
   the quote. A field that `config/methods.yaml` does not map is named in the note.
6. **Storing.** `label_tender(tender_id)` writes `tender.method_code` and `is_invitation_only`, and a
   DECISION audit row (`entity` `tender`, `details.decision` `method`) with the code, label, field,
   ACT NOW, note and quote, only when one of them changed. The e-mail (FR-032) reads the note from
   `identify()` or from that row. When nothing is found the stored label stays.
7. **No `tender_fact` rows.** The e-GP adapter stores the portal's text as the `method` fact
   ("Open Tender"); a code from the documents ("OPEN") next to it would count as a conflict every
   time. The method facts stay the readers' (ADR 0016).
8. **ACT NOW** is the method's `act_now` in `config/methods.yaml` (single-source intent, EOI,
   negotiations). The Deadline Board (FR-044) shows it from `tender.method_code`.
9. **Portal values** added from the recorded samples of 15 Dec 2026: PPIP's "Framework Agreements"
   and "Specially Permitted Method" (to OTHER).

## Consequences

- Call `label_tender` after the documents are processed and again when they change (pipeline,
  FR-042). Until then `tender.method_code` is empty.
- Documents that disagree among themselves are not reported here; FR-074 adds the "confirm the
  method" note (T14).
- `make evaluate LIVE=1` now records the label from the documents only (a fixture has no portal
  field), so T06, whose document never names its method, is wrong there; on the portal it is right.
- The rules were made from the 14 build tenders and the fixtures in `tests/fixtures/methods/`; a new
  wording is a new rule and a new fixture.
