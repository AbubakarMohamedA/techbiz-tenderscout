# ADR 0027: Eligibility matching and verdicts

- Status: Accepted
- Date: 2026-12-17 (FR-029)

## Context

Blueprint §11.1 says how each kind of requirement is matched, §11.2 gives the verdict rules and §11.4
how each verdict is alerted. Some points are open or disagree: §11.2 puts an UNKNOWN mandatory item
under ELIGIBLE_WITH_GAPS, while §15.10.3 says an unanswered (❓) one makes the tender NEEDS_REVIEW. Lead
times in the catalogue are free text. The extractor (FR-020) gives no role, degree or certificate as
values. The portfolio is filled by FR-050, capabilities by FR-051, and verdicts per lot by FR-060.

## Decision

1. **Rules, no Claude** (`tenderscout.eligibility`). `assess(tender_id)` matches every requirement, decides
   and stores one `eligibility_assessment` (`model_version` `rule:eligibility-1`, `lot` `ALL`) with a
   `requirement_match` per requirement. The same answer again stores nothing. `fit_score` and
   `technical_est_score` stay empty: they are FR-030's.
2. **Which item** a requirement asks for comes from the catalogue's rules (ADR 0018) and the checklists'
   key names (ADR 0022), so one answer serves all three. A new item becomes an open question in the
   register. Of several items in one requirement, the worst answer counts.
3. **Order of the rules:** no closing date, or no mandatory requirement read → NEEDS_REVIEW (ADR 0016);
   then NOT_ELIGIBLE; then a mandatory item **nobody has answered** → NEEDS_REVIEW (§15.10.3); then gaps →
   ELIGIBLE_WITH_GAPS, with every other UNKNOWN (§11.2); then low confidence → NEEDS_REVIEW; else ELIGIBLE.
   This keeps both passages: the question is ours to answer, the other unknowns are in the tender.
4. **Dates.** Already run out: NOT_MET, a compliance gap (§12.3). Valid today but not on the closing day:
   PARTIAL, "Renew before <closing day>" (§11.1); its lead time is not used, as §11.2 lists PARTIAL under
   gaps. "Valid for the tender validity" is held against closing + `bid_validity_days`.
5. **Lead time** is read from the start of the catalogue's text ("14 days once ..."). "Cannot be ..." and
   "treat as long" mean not in a tender period, so a missing ICTA accreditation or ISO certificate is
   NOT_ELIGIBLE (§21, risk 13). When the text gives no time, the gap counts as obtainable.
6. **Figures** below what is asked are hard gaps. When the quote does not state the figure
   (`normalised.unconfirmed`), a person decides instead. Our own figures are never written into the
   explanation, which is stored and sent.
7. **AGPO.** The group comes from the triage (`tender.reserved_group`). Another group, no certificate or
   an expired one: NOT_ELIGIBLE. Not answered, group not recorded, or documents that name several groups
   of which we hold one: NEEDS_REVIEW.
8. **Key staff.** Role, degree and certificates are read from the words by rules; "an advantage" is not
   asked. A role the rules cannot read, or two roles in one sentence, is UNKNOWN. Each position is looked
   at by itself, so one profile can serve two: the explanation names the profile for a person to see. It
   also says that the degree's subject and the years in the field are not checked (ADR 0021).
9. **Projects** count by value, completion date and papers, the most similar first. The blueprint gives no
   similarity limit, so a person is told to check. An empty portfolio is "Evidence not available", a gap
   and not a refusal (§12.0). Only a contract value that none of our projects reached is a hard gap.
10. **Forms, declarations and rules of procedure** are MET "to prepare". A tender security is always
    PARTIAL: nothing records that a guarantee was arranged. Rules that open with joint ventures, foreign
    or state-owned tenderers are NOT_APPLICABLE: we are one Kenyan private firm tendering alone.
11. **Product requirements** are UNKNOWN ("not compared"), and do not decide when they are scored.
12. **Lots.** One verdict per tender until FR-060. A requirement of one lot only rules the tender out when
    every lot has such a gap.
13. **Alerts.** `notice_for(verdict)` gives the label, the sentence, and whether a draft and WhatsApp go
    with it. Only ELIGIBLE says "you can apply because you meet all the requirements".

## Consequences

- Call `assess` after the triage, and again when requirements, register, profiles or the closing date
  change. The pipeline (FR-042) wires it.
- Few tenders will be ELIGIBLE at first. Every tender with a security, or with similar projects while the
  portfolio is empty, is at best ELIGIBLE_WITH_GAPS, and NEEDS_REVIEW until the register is filled in.
- With invented answers, the recorded extractions of T04 and T08 both gave NEEDS_REVIEW. That was a look
  at how real wording is matched, not a measure of the verdict.
- **A6 is not shown.** No Bid Manager has given a verdict on any tender. The test
  `test_the_verdicts_agree_with_the_bid_manager_on_20_tenders` (`make quality`) reads
  `tests/golden/verdicts.json` and fails until that file holds 20 reviewed live tenders.
- FR-034 takes the gap type and lead time from `Outcome.hard` and `Outcome.lead_days`.
- Explanations and summaries hold our status (held, valid-until dates), so FR-048 must cover
  `requirement_match` and `eligibility_assessment` when it encrypts the register.
