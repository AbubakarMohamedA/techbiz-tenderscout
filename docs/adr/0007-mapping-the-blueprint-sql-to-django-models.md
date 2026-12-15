# ADR 0007: Mapping the blueprint's SQL to Django models

- Status: Accepted
- Date: 2026-12-15 (FR-002)

## Context

Blueprint §7.1 asks for Django models with the table, column and constraint names of its SQL (§7,
§7.1 and the 11 tables defined next to their features: 47 tables). The SQL leaves some points open,
Django has no field for `char(64)` or `vector(n)`, and the FR-002 tests ask for a CHECK on
`tender.method_code`, which the SQL does not have.

## Decision

1. **Layout.** Models live in the `tenderscout.db.models` package, one module per area (tenders,
   extraction, evidence, assessment, history, operations, entities). `User` stays in the package
   itself (FR-001). Tests compare the database with the blueprint's own SQL, read from
   `docs/blueprint.md`, so a change to either side is caught.
2. **Names.** Tables and columns as in the SQL. The SQL's unnamed constraints get the names
   PostgreSQL would give them: `<table>_<column>_check`, `<table>_<columns>_key`,
   `source_citation_check`. `one_chosen_fact` as written. Foreign-key constraint names are Django's,
   since the SQL names none; Django also indexes foreign-key columns. Index names are limited to 30
   characters in Django, so the SQL's unnamed indexes are `tender_closing_at_idx`,
   `tender_ref_normalised_idx` and `llm_task_status_priority_idx`.
3. **Types.** `bigserial` is a `bigint` identity column. `char(64)` is `Sha256Field`; `vector(n)` is
   a small `VectorField` of our own (list of floats), not the `pgvector` package, which would bring
   numpy now; FR-006 can switch when it adds similarity search. The dimension is `EMBEDDING_DIM`
   (1024); changing it makes `makemigrations --check` fail until a migration is written. `DEFAULT`s
   are database defaults (`db_default`), so rows written outside Django get them too. Columns
   without NOT NULL are optional.
4. **Deletes.** `ON DELETE CASCADE` is done by PostgreSQL (`DB_CASCADE`). A reference without ON
   DELETE is NO ACTION (`DO_NOTHING`): deleting a tender that still has, say, an award is refused.
   Django creates foreign keys `DEFERRABLE INITIALLY DEFERRED`, so the refusal comes at commit.
5. **CHECKs.** Every CHECK in the SQL, plus `tender_method_code_check` with the 14 codes listed for
   `tender.method_code` in §7 and §9.7 (the same list as `config/methods.yaml`); NULL allowed until
   the method is known. No other codes (such as `RFB`) are added. Values listed only in comments
   (`tender.status`, `doc_type`, the §7.1 columns `doc_family`, `reserved_basis`, `origin`,
   `tender_score.score_role`, `pass_basis`) get no CHECK; the FRs that fill them may add one.
6. **Open points.** `source_citation.criterion_id` references `evaluation_criterion(id)` from the
   start, `ON DELETE CASCADE` like its two siblings. `document.template_id` references
   `known_template(id)`. The §7.1 added columns are optional.
7. **Migrations.** `0002_schema` creates the `vector` extension first (reversing drops it), then
   all tables. Composite primary keys use `CompositePrimaryKey`; the migration was edited so those
   six tables are created whole, after the tables their keys point at (the autodetector split them).

## Consequences

- The schema matches the blueprint's SQL, checked by tests on every run.
- Production needs the `vector` extension: the migration creates it if the database user may, and
  skips the step if a database administrator created it first.
- Later FRs change the schema through new migrations; changing a column of the blueprint also
  means changing the blueprint, or the tests fail.
