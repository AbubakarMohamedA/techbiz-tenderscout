# ADR 0017: Scoring tables and pass marks

- Status: Accepted
- Date: 2026-12-16 (FR-073)

## Context

Blueprint §7.1 gives the tables `evaluation_table` and `evaluation_criterion`, the order of the sources,
and "a bid passes only if it meets every pass mark". It does not say where the code lives, who reads
tables from prose, which source's table is stored (the table has no source column), or how the
pass mark of T10 (40 of 50 marks = 80 of 100) compares with that of another source.

## Decision

1. **Place.** The code is `src/tenderscout/scoring/` (Appendix A names no place; `evaluation/` is the test
   harness). No migration: FR-002 made the tables.
2. **Readers.** e-GP's Mark & Score workbook has a fixed layout, so the bot reads it itself, as part of the
   `process.document` task and without Claude. Tables in prose come from the extractor (FR-020), which
   calls `save_tables()` with every table of one source, each criterion with its quote.
3. **Which source.** Each source's total and pass mark become facts (`marks_total`, `passmark`), so the
   order of §7.1, addenda and conflict questions work as in ADR 0016. The tables stored are those of
   the source whose `marks_total` is chosen. Tables of different sources are never mixed.
4. **The `passmark` fact and `tender.passmark` are out of 100**, whatever the table's scale: 80 for T10,
   100 for T04 (80 of 80). The table keeps the published value and its basis. Tables with different
   pass marks give a text, and then `tender.passmark` is empty.
5. **Tables follow the facts.** After every change of facts, the pass mark, weights and `score_role` are
   copied to the stored tables, those of the lot before those of all lots. So an addendum that changes
   only the pass mark, or a person's `confirm()`, needs no new reading.
6. **`score_role`.** A technical weight above zero gives RANKS. Without one the evaluation method decides:
   QCBS, QBS, FBS, rated criteria and most advantageous give RANKS; lowest evaluated, least cost and
   yes/no give GATE. If neither is known it stays empty.
7. **Tables that do not count.** A table is left out if the reader gives the passage that cancels it, or
   if all its criteria are found only in a list of contents (dots, then a page number).
8. **Components.** The workbook of T07 gives both tables the same name, so they become A and B in their
   order. Tables with different names keep them.
9. **A workbook that contradicts itself** (criteria, table total and summary disagree) is not used. The
   audit log says so. Criterion minimums that do not add up to the total are normal rounding.
10. **Checking a bid.** `check_bid()` compares on the score scale, without rounding, and lists every minimum
    not met. Criterion minimums are assumed to be enforced, and the result carries that sentence. A
    table without a pass mark never gives "passed".

## Consequences

- FR-020 must give a pass mark through `save_tables()` with its basis, not as a bare fact: a `passmark`
  fact of 40 would be read as 40 out of 100. It also saves `evaluation_method`, `weight_technical` and
  `weight_financial` (shares from 0 to 1) as facts. Until then e-GP tenders have no `score_role`.
- Where a group of marks is weighted (T01: 50 marks count for 30), the reader scales them first. If the
  criteria still do not add up to the stated total, the table is stored and the audit row lists it
  under `sum_differs`.
- Reading a source again replaces its rows, so the ids of criteria change.
- If a person confirms the total of another source, its tables appear when that source is read again.
- `bands` and `is_objective` are empty for workbook tables: the workbook has them only as prose.
- T03, T10 and T21 are held back from rule work, but FR-073 names them in its tests. The rules were made
  from the other workbooks. The two passages of T03 were read in this session, and decision 7 answers
  them, so T03 is no longer a fair test of that rule.
