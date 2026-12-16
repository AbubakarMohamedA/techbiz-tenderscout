# ADR 0018: Compliance Catalogue

- Status: Accepted
- Date: 2026-12-16 (FR-024)

## Context

Blueprint §15.5 describes the Compliance Catalogue: every requirement across the learned tenders,
grouped by stage and by firm/staff level, normalised into items, with counts ("n of N", % from 50
tenders), thresholds, issuing body, 2 to 3 sources, our status (Held / Expiring / Missing) and a
priority. Version 1 comes from the synthesis of the 21 analysed tenders
(`tender/synthesis/compliance-catalogue.yaml`) and is labelled "sample of 21 tenders". §7 names no table
for the catalogue, and the blueprint does not say how wording is normalised without Claude, where our
answers live, or how a refresh treats the 21 sample tenders.

## Decision

1. **Tables.** Two new tables, `catalogue_version` (what a version was counted from, and how many
   tenders a person checked) and `catalogue_item` (one row per version and item key; composite key).
   Every refresh writes a new version and older versions are kept. Migration 0004.
2. **Data in the repository.** `src/tenderscout/catalogue/sample.yaml` is generated from the synthesis
   by `tools/catalogue_sample.py` (references, method, entity type and person-check from
   `tests/golden`). It takes only the columns the catalogue shows, and the tool stops if anything looks
   like an e-mail, phone number or a titled name. The synthesis itself stays outside the repository.
3. **Normalising wording: rules, no Claude.** `rules.yaml` maps the requirement types of §10.3 and
   regular expressions on the text to item keys. They were written from the 14 golden tenders that are
   not held back (§8.3.3). A requirement no rule recognises is counted as unmatched and reported in the
   catalogue's notes, never guessed. A type with no item yet becomes a new item. That item is counted
   over the learned tenders only, because the sample was never searched for it.
4. **Our answers are not stored in the catalogue.** Status is read each time from `compliance_item`
   (register items) and active `staff_profile` rows (key-staff items). Forms signed for each bid show
   "Prepared for each bid". Missing register keys are created as unknown rows (audited). A refresh never
   touches the register. A lead time filled in by the Compliance Officer (`set_lead_time`, a role and not
   a name, audited) is copied into each new version.
5. **Sample and learned tenders together.** A refresh counts the learned tenders (training record DONE,
   or nightly software tenders with requirements) plus the sample tenders the bot has not learned
   itself. A sample tender is recognised by its normalised reference or e-GP Tender ID, so it is never
   counted twice.
6. **Saying who checked.** Every list (`as_text`, the Excel file, the command) starts with the version's
   label and notes. These say how many sample analyses a person checked ("No person has checked the
   analyses of the 21 sample tenders" today), that the sample was hand-picked, and how many learned
   requirements matched no item.
7. **Priority** is HIGH for a knockout item or one asked for by ≥ 30% of the tenders counted, as in the
   §15.5 table.
8. **Monthly refresh** is the beat job `catalogue.refresh` (`schedule.catalogue_refresh`, 05:00 on the
   1st). An item that is new since the sample and appears in 3 or more tenders learned in the last 31
   days gets one PENDING notification each for the owner (Telegram) and the Compliance Officer (e-mail).
   The senders belong to FR-043 and FR-032.
9. **Delivery.** `manage.py compliance_catalogue load|refresh|show|export|lead-time`. `export` writes the
   Excel file for management with the §15.5 columns first. Every cell is written as text, so tender words
   never become formulas. The e-mail delivery belongs to the e-mail FRs.

## Consequences

- Version 1 needs no census and no Claude, so the first tender e-mail does not wait for training.
- The rules have to grow as new wording is seen. Unmatched counts in the notes show where they fall
  short. The pattern library of §5.4.2 (FR-042) can take over from `rules.yaml` later.
- With a method filter, "Seen in" still shows the item's examples from any method: one example list is
  stored per item, not one per method.
- The Excel file shows our status, so it is private data and must not be sent outside the organisation.
