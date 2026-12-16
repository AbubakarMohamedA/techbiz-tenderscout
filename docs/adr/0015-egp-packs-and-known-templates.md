# ADR 0015: e-GP packs and known templates

- Status: Accepted
- Date: 2026-12-16 (FR-071)

## Context

e-GP gives one ZIP per tender. The blueprint names the columns (§7.1: `origin`, `pack_path`, `form_id`,
`form_title`, `template_id`, `tender.doc_family`, the table `known_template`) but not how to fill them, who
reviews a template, or how a changed line is found. We looked at the 15 packs of the analysed
tenders (649 files). Their file names are cut, every sheet declares the size `A1`, and e-GP fills in the
first choice of every drop-down.

## Decision

1. **Origin** comes from the folder: form folders are `EGP_GENERATED`, "Document Upload By PPRA" and
   "Contract & Other Forms" are `PPRA_TEMPLATE`. The main PDF in the root is known by e-GP's footer. Any
   other file is `PE`, so an unknown layout is always read as the entity's own text.
2. **Type.** Forms are `OTHER`, or `PRICE_SCHEDULE` in the financial folder; `form_id` (from the title in
   B1) tells them apart. The entity's files are typed by words of their name; an unnamed file below
   "Schedule of Requirement" is `TOR`.
3. **Filled-in answers.** In e-GP's own workbooks these are left out of rows, text and chunks: every
   drop-down value, the words `YES`, `PRIME CONTRACTOR` and `PUBLIC` alone in a cell, and eight joined
   digits under a heading with "YEAR". They are kept in `Form.defaults`. Workbooks of the entity keep
   every cell.
4. **No scoring workbook** is a value in the audit row (`scoring`), not an error: 7 of the 15 packs have
   none.
5. **Rows.** One `document` row per content and tender (the schema's unique key), with the first path.
   A file the portal also lists keeps the portal's title and type. A ZIP inside a pack is not opened.
   The ZIP keeps its own row.
6. **Names.** Files are written as `0001`, `0002`, ...; `pack_path` keeps the original path. A name
   without the UTF-8 flag is read as UTF-8 if it is valid, else as cp437. The path check runs on the
   repaired name.
7. **Family** comes from the wording of the first six pages of e-GP's main document. If it is not
   recognised, the value already on the tender stays.
8. **Known templates** match on SHA-256 of the whole file, and only with a reviewer. A person approves
   one with `manage.py approve_template`; there is no screen in R1. None is approved in advance: the
   review is a person's work.
9. **Differences.** Approval stores the template's lines with their pages in `known_template.result`
   under `lines`. `changes_from` compares line by line (difflib), ignoring spacing, ligatures and
   e-GP's footer, and returns added and missing lines with their page.

## Consequences

- No migration was needed: FR-002 made the columns and the table.
- Extraction (FR-020) must call `reviewed_result(document)` first, and send a file to Claude only when
  that is `None`. It gets nothing from this until a person has approved templates.
- Of the 73 different PPRA files in the 15 packs, 61 occur in more than one pack, so reviewing
  them once pays off.
- The family is recognised by fixed phrases. New wording gives no family, never a wrong guess.
- The real packs are third-party documents and stay out of Git. `EGP_PACK_DIR` names the folder; CI sets
  `none` and runs only the packs made up in `tests/documents/egp.py`.
