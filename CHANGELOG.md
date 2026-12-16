# Changelog

All notable changes to TenderScout, newest first ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/)).
Each entry names the FR it belongs to (docs/FR_REGISTER.md). The history of the K09 kit this
project started from is in git (commit 7ef918a) and is not repeated here.

## [Unreleased]

### Added
- FR-072: facts with sources, conflicts and questions, `tenderscout.facts`. `save_facts` keeps every value
  of a key fact with its source, state and citation in `tender_fact`; one is chosen by the order of
  blueprint §7.1 or by a person (`confirm`), and an addendum replaces both. `deadlines` and
  `alert_dates` give the earliest date while sources disagree; a tender without a closing date is
  NEEDS_REVIEW and "date missing". Blanks, "N/A" and "as per contract" are states, never values. The end
  of the bid validity is computed and shows its rule. Conflicts and gaps become questions in
  `open_question` and in `email_section`; nothing is sent. `documents.quotes` checks that a quote is on
  its page. ADR 0016.
- FR-071: e-GP pack reader and known templates. A stored ZIP becomes one `document` row per file with
  `origin`, `doc_type`, `pack_path` and, for forms, `form_id` and `form_title` from cell B1; the task
  `process.document` does it and sends each file on. Sheets are read in full although they declare
  `A1`; answers that e-GP filled in never reach the text; a pack without Mark & Score workbook is
  recorded as such; `tender.doc_family` is set from the main document. `manage.py approve_template`
  records a person's review of a template: exact copies are recognised by SHA-256, and for other files
  the differing lines are found with their page. ZIP names without the UTF-8 flag are repaired.
  `EGP_PACK_DIR` names the real packs for the tests. ADR 0015.
- FR-019: document processor, `tenderscout.documents`. The type comes from the file's bytes; `.doc`,
  `.rtf` and `.docx` become PDF and `.xls` becomes `.xlsx` with headless LibreOffice; text per page
  (workbooks: per sheet); OCR of pages with fewer than 50 characters, recorded in `document.ocr_used`;
  sections of Kenyan standard tender documents; chunks of about 1,000 tokens with 15% overlap and
  page numbers, embedded into `doc_chunk`; ZIP files unpacked within 200 MB and 500 files, with path
  traversal, links and passwords refused. Celery task `process.document` on the new queue `process`.
  New dependencies `pymupdf`, `ocrmypdf`, `openpyxl`, `defusedxml`, `olefile`; the worker and CI need
  LibreOffice, Tesseract and Ghostscript. ADR 0014.
- FR-007: scheduler, run locks and run records. Celery with Redis; the Beat schedule comes from
  `config/settings.yaml` and `MAIN_RUN_CRON`, in Africa/Nairobi time. `portal_run()` allows one run per
  portal at a time (Redis lock, 30-minute TTL, renewed while the run works) and records start, finish,
  status and counters in `crawl_run`. The scheduled tasks are placeholders: crawls record `SKIPPED`.
  Broker certificates are checked over TLS. Local Redis: `tools/dev-redis.sh`, `make redis`, started by
  `make check`; CI service. New dependencies `celery` and, for mypy, `celery-types`. ADR 0011.
- FR-004: audit log. `tenderscout.audit.record()` writes one `audit_log` row per action (crawl,
  download, extraction, decision, register change, message); `save_register_row()` saves a register
  row and records old → new; `tender_history()` returns a tender's rows in time order. The rows are
  append-only through the models. ADR 0010.
- FR-075: golden fixtures and evaluation harness. `tests/golden/` holds the expected results of the 21
  analysed tenders, without contact details, with a schema, the hashes of the source texts, the
  numbers a person must check and the seven held-back tenders. `tenderscout.evaluation` checks the
  fixtures (schema, citations, numbers), normalises types and pass marks, and measures recorded
  answers: mandatory recall with every miss by tender and code, wrong thresholds, citations, method
  and software labels. No go-live check passes while a fixture is unchecked by a person.
  `make evaluate`, `make golden-import`, `GOLDEN_SOURCE_DIR`. New dependency `jsonschema`. ADR 0009.
- FR-003: object storage. `common.storage.ObjectStore` for any S3-compatible server (boto3): SSE-S3
  on every object, SHA-256 of every file in its metadata and checked on read, no second object for
  the same bytes, clear errors for missing settings, a missing bucket, refused credentials or an
  unreachable server. `common.storage_keys` builds every key of the blueprint §7 layout. Staging and
  production require `S3_BUCKET`, `S3_ACCESS_KEY` and `S3_SECRET_KEY`. Unit tests on moto; an
  integration test on SeaweedFS 4.58 in a podman container. `EGP_ENABLED` (Appendix B, blueprint
  3.6) is read as a typed setting so FR-001's Appendix B check passes again. ADR 0008.
- FR-002: database schema. All 47 tables of blueprint §7, §7.1 and those defined next to their
  features (§5.4, §8.4, §8.6, §9.6, §11.9, §12.2, §13.9, §15.10) as Django models in
  `tenderscout.db.models`, with the blueprint's table, column and constraint names, CHECKs,
  unique keys, the `one_chosen_fact` partial index and `vector(1024)` columns; reversible migration
  `0002_schema` (creates pgvector). Dev and tests on PostgreSQL 16 with pgvector in a local container
  (`tools/dev-db.sh`, `make db`, started by `make check`; `docker/compose.dev.yml`; CI service).
  ADRs 0006 and 0007.
- FR-001: project skeleton from the K09 Django kit. Typed settings from environment variables
  (blueprint Appendix B; `TENDERSCOUT_` names for the web settings) and from `config/keywords.yaml`,
  `methods.yaml` and `settings.yaml` (Appendix C, §9.7, §18.3), checked at start-up with every problem
  named and no value shown; secrets also from `*_FILE`. Django auth, sessions, admin and a custom user
  model (`tenderscout.User`, table `app_user`); staff-only API by default; health probes. `make check`,
  `make quality`, `make live`; `.env.example`; CI updated to the new gates. ADRs 0001–0005.

### Removed
- FR-001: the kit's example feature, stored-procedure layer and its tools, citizen identity-provider
  login and dev IdP, Kiswahili gate, document-header and traceability gates, copied playbooks and
  governance files, and the kit ADRs that no longer apply.
