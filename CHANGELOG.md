# Changelog

All notable changes to TenderScout, newest first ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/)).
Each entry names the FR it belongs to (docs/FR_REGISTER.md). The history of the K09 kit this
project started from is in git (commit 7ef918a) and is not repeated here.

## [Unreleased]

### Added
- FR-047: monitoring and system alerts (`tenderscout.monitoring`, task `monitoring.check`, Beat job `monitoring`
  every 5 minutes). New alerts: run missed (26 hours), no new tenders after a working day, over 10% of a day's
  documents unreadable, messages that failed twice, and the Claude budget also when no task waits. Every system
  alert now also goes by email to the role `SYSTEM_ADMIN` (else `ALERT_EMAILS`), and a halted or changed portal is
  told once in 24 hours instead of every run. `manage.py metrics` serves the Prometheus metrics of §17.1 on
  127.0.0.1:9464. Sentry with `SENTRY_DSN` only, without messages or data. The Telegram topics alert waits for
  FR-079's self-test. New settings `monitoring.*` and the role `SYSTEM_ADMIN` in `config/settings.yaml`. New
  dependencies: `prometheus-client`, `sentry-sdk`. No migration. ADR 0041.
- FR-044: Deadline Board (`tenderscout.board`, task `notify.deadline_board`, Beat job `deadline-board`). Once a
  night, when every tender is told or at the cut-off: open tenders by closing date, "Best chances",
  registration calls, submitted bids, compliance warnings and holiday/weekend warnings, by email with
  `Deadline_Board_<date>.xlsx` and `TenderScout_Deadlines.ics`, and pinned in Telegram. `/deadlines` works.
  A tender with "still processing" stays so until FR-042 queues its messages. New dependencies: `holidays`,
  `icalendar`. No migration. ADR 0040.
- FR-043: private Telegram bot (`tenderscout.telegram`, `manage.py telegram_bot`, task
  `notify.tender_telegram`). Answers only the owner and leaves groups. Tender alerts with buttons and the
  portal-documents ZIP; `/today`, `/open`, `/top`, `/tender`, `/gaps`, `/pack`, `/pursue`, `/skip`, `/watch`,
  `/email`, `/promote`, `/intake`, `/comply`, `/staff`, `/checklist`, `/stats`, `/status`, `/rerun`; the other
  commands name the FR that brings them. Sends the waiting Telegram rows of `notification`, and the build
  progress every evening. Long polling, no public address. Alerts are not queued by anything until FR-042.
  No migration or Python dependency. ADR 0039.
- FR-032: per-tender email (`tenderscout.notify`, task `notify.tender_email`). Verdict, score, How to submit,
  checklist, every notice field, document register, cited requirements and gaps, with the portal's files in
  parts of at most `EMAIL_MAX_MB`. A new version replies in the same thread with "What changed"; nobody gets
  the same version twice. Tenders with nothing to build go to the weekly digest. Staging sends to a local
  Mailpit (`make mail`). Not queued by anything until FR-042. No migration or Python dependency. ADR 0038.
- FR-017: software classifier (`tenderscout.classify`). The keyword rules (Appendix C, plus our own
  `include_more` words in `config/keywords.yaml`) send likely tenders to Claude (`CLASSIFY`, Haiku), with
  the notice on e-GP. Accepted at ≥ 0.6; 0.4 to 0.6 is listed under "Possible software tenders"
  (`manage.py possible_tenders show`), and `/promote <id>` fetches and processes one at once (task
  `crawl.fetch_tender`, run mode `ONE_TENDER`). Decisions are audit rows (`tender_classification`). The
  nightly runs now download the software tenders, and each stored document goes to the processor
  exactly once (`documents.handover`), also from manual e-GP intake. New setting
  `classifier.wait_minutes` (30). `portals/ledger.py` split (`portals/snapshot.py`). No migration or
  dependency. ADR 0037.
- FR-015: read-once ledger (`tenderscout.portals.ledger`). Before any download, each wanted tender's
  fingerprint (closing time, file and addendum ids, status; on e-GP the list row and notice) is checked
  against `processing_ledger`. An unchanged tender is skipped completely. A new or changed one gets only its
  new files and goes to the pipeline soonest closing first, with pack version = evaluations. A change
  queues one `UPDATED` notification saying what changed. A cancellation queues one `CANCELLED`, if the
  tender was notified before. PPIP addenda and their files are now read. A file that failed is tried
  again the next night. PPIP's list is read on past its early stop until every open tender in the
  ledger has been listed. No migration, setting or dependency. ADR 0036.
- FR-014: cross-portal de-duplication (`tenderscout.portals.dedup`). A tender listed on one portal that is
  already recorded from the other, with the same procuring entity and either the same normalised
  reference or a title at least 0.92 similar closing the same day, gets a second `tender_source` row
  instead of a new `tender`. The first portal keeps its values; the second fills gaps. Every recorded
  tender now has `tender_ref_normalised`. No migration, setting or dependency. ADR 0035.
- FR-013: category gate (`tenderscout.portals.gate`) for both portals, before any download. Services are
  kept. Goods are kept when their title, description or e-GP notice looks like software or is unclear.
  Works are dropped. Supplier-registration calls are kept in every category and marked
  `is_registration_call`. Categories are matched by each portal's own ID (3 and 4 are swapped between
  them). Every drop is an audit row with category and reason. The main run now records the kept
  tenders, without documents until FR-017, and its first such run reads every page. Golden fixtures:
  the nine "goods-type" tenders now have the portal's real category, and T06 its method (RFP). ADR 0034.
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
- FR-080: e-GP manual intake, the fallback for when the adapter is off. `take_in()` records files a person
  downloaded as a tender of portal `EGP` and source `manual`, each file once by hash, and refuses them
  without a tender reference. `manage.py egp_intake <folder>` reads an upload folder. `manual_mark()` says
  that a tender was added by hand and by whom (a role or short handle). `store_tender` keeps that mark
  when the adapter later sees the tender. No migration, setting or dependency. ADR 0033.
- FR-011: e-GP adapter (`tenderscout.portals.egp`), on by default, off with `EGP_ENABLED=false`. The main
  run opens `/tender` in a visible Chromium and pages through the whole Active tab by clicking. For a
  wanted tender it clicks to the notice, saves the page as PDF, stores the details, and downloads the
  documents, each once per version of the notice. Closing, opening and clarification dates, category
  and method become `tender_fact` rows that cite the saved notice. A notice with no closing date opens
  a question and the tender is kept. Until FR-013 and FR-017 choose which tenders are wanted, none is.
  The engine now refuses to open e-GP's hash addresses. ADR 0032.
- FR-009: PPIP adapter (`tenderscout.portals.ppip`). The main run opens `/tenders` and fetches
  `/api/active-tenders` from inside the page, 50 a page, newest first. It stops at the first page
  that is older than the last successful run minus 2 days. Tenders become `TenderStub`s, with
  `close_at` in Africa/Nairobi time. Wanted tenders get `tender` and `tender_source` rows (by ocid,
  with no personal data), and their `documents[]` are downloaded, each once. Until FR-013 and FR-017
  choose which tenders are wanted, none is. A changed page shape halts the run and alerts the owner;
  an unreadable tender is skipped with a `portal_schema_drift` alert. In the test settings the
  engine opens only 127.0.0.1. ADR 0031.
- FR-008: browser engine for the portals (`tenderscout.portals`). `crawl()` gives an adapter one paced
  Chromium context per portal and run: random 3–8 s waits, `/api/` JSON captured per page with the DOM
  as fallback, downloads by click or address that are hashed, uploaded and never fetched twice, a HAR
  file and screenshots per run under `runs/{run_id}/`. A 403, 429, 401, CAPTCHA or login page halts
  the run and queues the owner's and System Admin's alerts; back-off 30 s → 2 min → 10 min and a
  circuit breaker after 10 errors in a row. e-GP always gets a visible stock Chromium (Xvfb on the
  server). New dependency `playwright` 1.66.0. ADR 0030.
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
