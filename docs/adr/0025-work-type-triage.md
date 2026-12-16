# ADR 0025: Work type and "nothing to build" triage

- Status: Accepted
- Date: 2026-12-17 (FR-074)

## Context

Blueprint §9.3.1 gives every software tender a work type. `LICENCES_ONLY`, `SUPPORT_MAINTENANCE` and
`HARDWARE_OR_SERVICE` set `nothing_to_build`, and those tenders go to a short digest with the
reason, stay searchable and get no draft. A direct award to a named supplier goes to the digest
too. §7.1 adds `tender.work_type`, `nothing_to_build`, `named_supplier`, `reserved_group` and
`reserved_basis` (`FIELD`, `DE_FACTO`, `CONFLICT`). The blueprint does not say how the type is
found, what "the main system" is, which digest is meant, where the "confirm the method" note is
kept, or how a reservation is stored when the documents and the field disagree. The extractor
(FR-020) gives requirements, not the analyses' `systems[]` list.

## Decision

1. **Rules, no Claude call** (`tenderscout.triage`), like the method labels (ADR 0024), so the
   triage also runs in `off` mode (§5.4.2). The work types are the analyses' `build_type` values.
2. **Systems.** The title, each lot title (`tender_lot`) and, from the tender's own terms of
   reference only, software it asks to be developed ("develop and implement a robust SMS
   gateway", T08). Standard conditions say "design, development and implementation" of
   anything, so other parts are not read for this.
3. **Main system.** The title's type; with no typed title, the type most lots have. If that type
   has nothing to build but another system is buildable, the first buildable one is the main
   one: a buildable part is an opportunity (§9.4). The other types are listed with the system that
   gave them (audit row, `others`).
4. **Rules, first match wins:** upgrade words, development words, customisation, implementation
   words with a system noun, hardware and services (hosting, SSL, bulk SMS, servers ...),
   licences and subscriptions, support and maintenance, a bare system noun (implementation),
   a bare "software" (a product: licences). A title the rules cannot read gets no type and stays
   in the main queue.
5. **Digest, no draft.** A tender goes to `digest()` when it has nothing to build, or when its
   method's `handling` in `config/methods.yaml` is `LOG_ONLY` (direct procurement). `in_main_queue`
   tells the e-mail and draft FRs (FR-032, FR-054) to skip it. Nothing is deleted or hidden, so
   the tender and its chunks stay searchable. The digest's sending belongs to FR-032.
6. **Named supplier** is read only for `LOG_ONLY` methods, from the terms of reference, data sheet,
   special conditions, invitation, addenda and notice: first a company tied to the contract by
   its words ("from the developer and IPR holder, X Co. Ltd", "direct procurement from M/s X
   Limited", "the service provider is X"), else the company the terms of reference name most.
7. **"Confirm the method" note (low priority)** when the documents name different methods: the
   method's name, and open-tender wording including PPRA's "open competitive method" (FR-021 does
   not read it; as a reason to check, it counts). Open wording does not contradict a method anyone
   may answer (not invitation-only, not `LOG_ONLY`): an openly advertised RFP or framework is not a
   disagreement (T04, T08). The note is kept in the DECISION audit row and shown in the digest.
8. **Reservation.** A mandatory AGPO certificate reserves the tender whatever the method says
   (T12). Items marked "if applicable" do not. `FIELD`: the portal says so and the documents agree,
   are silent or narrow the group down; `DE_FACTO`: only the documents say so; `CONFLICT`: they
   name different groups, or the documents name several. Several groups are stored joined by
   commas (`AGPO_PWD,AGPO_YOUTH`), so FR-029 can ask a person.
9. **Audit.** `triage_tender` writes a DECISION row (`details.decision` `triage`) only when the
   triage changes, as ADR 0024 does for the method.

## Consequences

- Call `triage_tender` after `label_tender` (FR-021) and the extraction (FR-020); the pipeline
  (FR-042) wires it. Until then the columns are empty and every tender is in the main queue.
- Measured on held-back tenders without tuning: T16, T17 (build), T18 as typed, T21 buildable, T14
  noted, T12 reserved. On the 14 build tenders the types match the table in
  `tests/triage/test_rules.py`; only T15 gets a method note.
- Known limit: a tender titled "support and maintenance" that hides real development is typed
  `SUPPORT_MAINTENANCE` unless its terms of reference ask to develop a named system. The analyses
  judged at least one such tender buildable, so the digest line keeps its reason and a person can
  promote it. A new wording is a new rule and a test.
