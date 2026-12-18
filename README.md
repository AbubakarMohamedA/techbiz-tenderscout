# TenderScout: Developer Guide

**Repository:** `techbiz-tenderscout` (organisation GitHub account) · **Python package:** `tenderscout` · **Language:** Python 3.14, Django 6.1

TenderScout is TechBiz Africa's internal bot. Every night it reads Kenya's two public procurement portals, **e-GP Kenya** (`egpkenya.go.ke`) and **PPIP** (`tenders.go.ke`), and finds **software tenders**. For each one it works out what the tender requires and how well we would score. It then emails the bid team a complete package, sends a nightly **Deadline Board**, and keeps everything in a private Telegram bot.

This README tells you **how to build it**: which files you have, how to set up, how to work through the functional requirements (FRs) test-first, how to mark an FR complete and commit it, and how progress is measured.

> **Read first:** `TenderScout_System_Blueprint.md`, in particular the **Management Summary**, §3 (rules for accessing the portals), §4 (what we verified on the portals), §5 (architecture), §19.4 and **Appendix J** (how the build is done). The blueprint is the specification. This README is the working guide.

---

## 1. Files in this pack

| File | Put it in the repo at | What it is | Do you edit it? |
|---|---|---|---|
| `TenderScout_System_Blueprint.md` | `docs/blueprint.md` | The full specification: what to build and why. Every FR points to its sections. | Only with the tech lead's approval. Record changes in Appendix I (version history). |
| `FR_REGISTER.md` | `docs/FR_REGISTER.md` | The **76 functional requirements** in build order, each with a checklist. **The single source of truth for progress.** | Yes: tick boxes and change statuses as you work (rules in §4–5 below). Never delete or weaken checklist items. |
| `progress.py` | `tools/progress.py` | Reads the register and prints % done; starts and completes FRs. | No (only bug fixes, done as an FR fix). |
| `fr_commit.sh` | `tools/fr_commit.sh` | Completes an FR: checks the checklist, runs all checks, marks it DONE, makes the local commit. | No. |
| `RELEASE-1-BUILD-PLAN.md` | `docs/RELEASE-1-BUILD-PLAN.md` | The order and dates for building Release 1 by 1 January 2027. | Tech lead updates it as dates move. |
| `README.md` (this file) | `README.md` (repo root) | Developer guide. | Keep it up to date as the setup changes. |

After copying:

```bash
chmod +x tools/fr_commit.sh
python tools/progress.py        # should show 0.0% and "Next FR: FR-001"
```

---

## 2. What you need installed

| Tool | Version | Used for |
|---|---|---|
| Python | **3.14** | Everything (the whole system is Python) |
| Docker or Podman, with Compose | current | PostgreSQL (with **pgvector**), Redis, MinIO, and the full stack |
| Git | current | Local commits per FR |
| Playwright (Python) + Chromium | pinned in `pyproject.toml` | Portal crawling (`playwright install chromium`) |
| LibreOffice (headless) | current | Converting `.doc`/`.xls` tender files |
| Tesseract 5 + `ocrmypdf` | current | OCR for scanned tender documents |
| Claude Code CLI | pinned | **Testing only:** Claude through the subscription (`LLM_AUTH_MODE=subscription`, blueprint §5.4) |
| An Anthropic API key | — | **Production** (`LLM_AUTH_MODE=api_key`), and live acceptance check A22 |

You also need:
- a **staging Telegram bot** (from @BotFather, with Threaded Mode on);
- a **test mailbox** (SMTP);
- a staging S3-compatible bucket (MinIO in Docker is fine).

Never use production credentials on your machine.

---

## 3. Getting started

1. **The repository** starts as a copy of the K09 Django kit, with the pack files in the places in §1.
2. **Start with FR-001.** FR-001 creates the project skeleton. It turns the kit into the bot's base:
   - `pyproject.toml` (Python 3.14, dependencies, ruff/mypy/pytest configuration);
   - the folder layout from blueprint **Appendix A**;
   - the settings loader for `.env` + `config/*.yaml`;
   - a `Makefile` with a `check` target (§3.1);
   - the `conftest.py` FR marker and `--fr` option (§3.2).
3. **Local environment:**
   ```bash
   make check                    # creates .venv with python3.14 and installs requirements-dev.txt (hashed);
                                 # starts the local PostgreSQL (tools/dev-db.sh start) before the tests
   cp .env.example .env          # optional: local overrides; no secrets in the file, use *_FILE paths
   make db                       # PostgreSQL 16 + pgvector on 127.0.0.1:5442 (podman, tenderscout-pg)
   .venv/bin/python src/manage.py migrate
   .venv/bin/python src/manage.py createsuperuser
   .venv/bin/python src/manage.py runserver   # admin at http://127.0.0.1:8000/admin/
   tools/verify.sh               # every local gate: make check, guards, deploy check, Semgrep, gitleaks, pip-audit
   ```
   State after FR-002: dev and tests use **PostgreSQL 16 with pgvector** in the podman container
   `tenderscout-pg` on `127.0.0.1:5442` (no password; local only). `tools/dev-db.sh start|stop|rm|status`
   manages it; with Docker Compose use `docker compose -f docker/compose.dev.yml up -d` instead. If the
   database is not running, pytest stops with the command to start it; database tests are never
   skipped. `TEST_DATABASE_URL` points the tests at another database. The schema is every table of
   blueprint §7, §7.1 and those defined next to their features (ADR 0007); on a server, the
   `vector` extension must exist or the migration user must be allowed to create it.
   State after FR-003: files go to S3-compatible object storage through `common.storage`
   (ADR 0008). Every object gets SSE-S3, so the server must have SSE configured. Staging and
   production need `S3_BUCKET`, `S3_ACCESS_KEY_FILE` and `S3_SECRET_KEY_FILE`; leave `S3_ENDPOINT`
   empty for AWS S3. The bucket must exist: the bot never creates it. Unit tests use moto. The test
   `tests/storage/test_s3_server.py` starts SeaweedFS 4.58 itself as the podman container
   `tenderscout-s3-test` on `127.0.0.1:18334` and removes it afterwards, or uses the server at
   `S3_TEST_ENDPOINT`.
   State after FR-075: `tests/golden/` holds the expected results of 21 analysed tenders. Read
   `tests/golden/README.md` first: seven of them are held back from prompt work. The source texts
   are third-party documents and are not in Git, so tell `make` once where your copy is:
   `echo 'GOLDEN_SOURCE_DIR ?= /path/to/tender/work' > local.mk` (git-ignored; the folder holds
   `<TID>/text/*.txt`; the default is `data/golden-sources`). Without it `make check` fails, because
   the citations cannot be checked. `GOLDEN_SOURCE_DIR=none` skips that one test on purpose (CI has
   no copy). To run `pytest` directly, export the variable.
   State after FR-004: code that crawls, downloads, extracts, decides or sends calls
   `tenderscout.audit.record()` once per action, with `tender_id` when a tender is concerned.
   Register rows (compliance, staff, registrations) are saved with `save_register_row()`, which
   records old → new. `audit_log` rows cannot be changed or deleted through the models (ADR 0010);
   keep secrets and contact details out of `details`.
   State after FR-007: Celery runs the daily schedule of `config/settings.yaml` (ADR 0011). Queue and
   run locks use Redis in the podman container `tenderscout-redis` on `127.0.0.1:6390`
   (`tools/dev-redis.sh start|stop|rm|status`, `make redis`, started by `make check`). The tests use
   its database 15 and empty it; `TEST_REDIS_URL` points them elsewhere. To run the jobs locally:
   ```bash
   export DJANGO_SETTINGS_MODULE=config.settings.dev; mkdir -p build
   .venv/bin/celery --workdir src -A config worker -Q crawl -c 1
   .venv/bin/celery --workdir src -A config worker -Q celery -c 1
   .venv/bin/celery --workdir src -A config beat -s "$PWD/build/celerybeat-schedule"   # one only
   ```
   Crawling code runs inside `scheduling.runs.portal_run()` and calls `run.progress()` after every
   page: that saves the counters and keeps the portal's lock. Until the crawlers exist (FR-009,
   FR-011) the scheduled crawls only record `SKIPPED` runs.
   State after FR-005: Claude is reached only through the queue in `tenderscout.llm` (ADR 0012).
   A feature registers a `TaskKind`, calls `queue.enqueue(...)` and reads `llm_task.output` once the
   row is DONE. Never call a client directly: that would skip the checkpoint and the budget stop.
   Beat looks at the queue every minute; the Claude worker is
   `.venv/bin/celery --workdir src -A config worker -Q llm -c 4`. Claude is off in dev and in the
   tests (`LLM_PRODUCTION_MODE=off`), and every test gets the fake client (`fake_llm` fixture).
   Subscription mode needs the Claude Code CLI (`claude`) on the PATH and
   `CLAUDE_CODE_OAUTH_TOKEN_FILE`; API mode needs `ANTHROPIC_API_KEY_FILE` and a price for every
   model in `config/settings.yaml` (`llm.prices_usd_per_million`). Pause and resume messages for the
   owner wait in the `notification` table until FR-043 sends them. Check A22 by hand (costs money):
   export both `*_FILE` settings, then `make live`.
   State after FR-006: embeddings and vector search are in `tenderscout.embeddings` (ADR 0013):
   `embed_texts()`, `embed_pending_chunks()`, `search_chunks()` and `nearest()` for any table with
   an `embedding` column. torch is the CPU-only build from PyTorch's index; `tools/lock.sh` writes
   that index into both lockfiles, so `pip install -r` reaches `download.pytorch.org`. The model
   is never downloaded by the bot: before processing documents, run once
   `.venv/bin/hf download BAAI/bge-m3` (about 2.3 GB, into `HF_HOME`). Every test gets the
   deterministic `fake_embedder` fixture; the real-model test runs with `make live`.
   State after FR-019: `tenderscout.documents` turns a stored file into `doc_chunk` rows (ADR 0014).
   After saving a `document` row, send `tenderscout.tasks.process.document.delay(document.id)`; the
   worker is `.venv/bin/celery --workdir src -A config worker -Q process -c 2`. It needs LibreOffice
   (Writer and Calc), Tesseract 5 with English, and Ghostscript in `/usr/bin`; on Ubuntu: `apt-get
   install --no-install-recommends libreoffice-writer libreoffice-calc tesseract-ocr ghostscript`.
   The tests use them too and fail without them. State after FR-071: send a stored ZIP to the same task, and every file in it gets a labelled
   `document` row and a task of its own (ADR 0015). The tests read the 15 real e-GP packs, which are
   not in Git: `echo 'EGP_PACK_DIR ?= /path/to/tender/egp' >> local.mk` (the folder holds
   `<e-GP id>_<date>.zip`; the default is `data/egp-packs`). Without them `make check` fails;
   `EGP_PACK_DIR=none` skips those tests on purpose (CI). After reading a PPRA file that comes back in
   many packs, a person approves it once, and its exact copies need no Claude call:
   ```bash
   .venv/bin/python src/manage.py approve_template <document id> --name "SD1 and SD2 forms" \
       --reviewed-by "Bid Manager" --family PPRA_IS --result reviewed.json   # give a role, not a name
   ```
   `reviewed.json` is a JSON object with the requirements and form fields. Code that asks Claude about
   a document calls `documents.templates.reviewed_result()` first; `changes_from()` lists the lines in
   which a document differs from a reviewed template, with their PDF page.
   State after FR-072: key facts (closing date, method, pass mark, ...) go through `tenderscout.facts`
   (ADR 0016). Code that reads a portal or a document calls `save_facts(tender_id, [Observation(...)])`
   with the value, the tender's own words and the quote, after the document was processed. **For the
   board, reminders and alerts use `deadlines()` or `alert_dates()`, not `tender.closing_at`:** when
   sources disagree they give the earliest date until a person confirms one with `confirm()`.
   `email_section()` gives the conflicts and open questions for the e-mail.
   State after FR-073: scoring tables are in `tenderscout.scoring` (ADR 0017). e-GP's Mark & Score workbook
   is read by the `process.document` task. Any other reader calls `save_tables(tender_id, source,
   [ScoringTable(...)])` with the pass mark inside the table, because **the `passmark` fact and
   `tender.passmark` are out of 100**. `pass_mark_text()` gives the pass mark in words, and `check_bid()`
   lists every minimum that a bid misses: total, lot, component and criterion.
   State after FR-008: the browser engine `tenderscout.portals` drives Chromium through Playwright
   (ADR 0030). Install the browser once with `.venv/bin/playwright install chromium`. The tests start it
   against small pages on 127.0.0.1 and never open a portal. e-GP always runs in a visible window, so
   its tests start their own Xvfb, and the crawl worker on a server runs under `xvfb-run`. A run's HAR
   file and screenshots go to object storage under `runs/{run_id}/` only: they hold cookies, so never
   save them in the repository.
   State after FR-009: the scheduled main run reads PPIP's active tenders with
   `tenderscout.portals.ppip` (ADR 0031). It reads back to the last successful run minus 2 days.
   Until the category gate (FR-013) and the classifier (FR-017) exist, it only counts the tenders:
   it records none and downloads nothing. Tests use the recorded answers in `tests/fixtures/ppip/`
   (made by `tools/ppip_fixtures.py`, without personal data). The test settings set
   `PORTALS_LOOPBACK_ONLY`, so no test can open a real portal.
   State after FR-011: the main run also reads e-GP's whole Active tab with `tenderscout.portals.egp`
   (ADR 0032), unless `EGP_ENABLED=false`. It needs a display: run the crawl worker under `xvfb-run`,
   or the e-GP run is recorded as `FAILED`. As for PPIP, it only counts tenders until FR-013 and FR-017
   exist. Tests click through a small copy of the pages (`tests/portals/egp_app.html`) that answers
   from `tests/fixtures/egp/` (made by `tools/egp_fixtures.py`).
   State after FR-080: e-GP tenders can also be given by hand, for when the adapter is off (ADR 0033).
   Nothing in it opens e-GP. Make one folder per tender in an upload folder, with the downloaded files
   and a text file `intake.txt`:
   ```
   reference: NIRA/913/0463/2026-27
   supplied_by: bid-manager
   egp_tender_id: 41495
   title: Lining of a canal
   ```
   `reference` and `supplied_by` are required. `supplied_by` is a role or short handle, never a name or
   contact details. Give the Tender ID when you can: two entities can use the same reference. When the
   files are all copied, run `.venv/bin/python src/manage.py egp_intake <upload folder>` (needs the `S3_*`
   settings). Each folder moves to `done/` or `refused/`, with a note beside it. Other code calls
   `portals.egp.manual.take_in()`, and `portals.by_hand.manual_mark(tender_id)` for the mark.
   State after FR-013: the main run records every tender the category gate keeps, on both portals, and
   still downloads nothing until FR-017 (ADR 0034). This replaces "only counts" in the FR-009 and FR-011
   notes above. The gate uses the words in `config/keywords.yaml`; after changing them, restart the
   workers. Dropped tenders are in the audit log: action `DECISION`, entity `listed_tender`, with
   category and reason. The first run that records tenders reads every page of PPIP's list, and on e-GP
   opens the notice of each unclear Goods tender, so expect it to take much longer than later nights.
   State after FR-014: a tender listed on both portals is one `tender` with a `tender_source` row per
   portal (ADR 0035). It must have the same procuring entity name on both, and the same reference or
   a title at least 0.92 similar closing the same day. Merges are in the audit log (`merged`).
   State after FR-015: a tender the classifier wants is downloaded and processed only when it is new or
   changed (read-once ledger, ADR 0036). Each evaluation is an audit row (`DECISION`, entity
   `processing_ledger`) with what was seen and what changed. `UPDATED` and `CANCELLED` messages wait
   in `notification` as `PENDING` for the senders (FR-032, FR-043). On e-GP, the notice of each wanted
   tender is still opened every night to see whether it changed.
   State after FR-017: the main run now downloads software tenders and sends each stored document to the
   processor once (ADR 0037). The classifier asks Claude through the LLM queue, so run the LLM worker
   too; a run waits at most `classifier.wait_minutes` for its answers, and what comes later is fetched
   the next night. `.venv/bin/python src/manage.py possible_tenders show` lists the possible software
   tenders (confidence 0.4 to 0.6); `possible_tenders promote <id>` fetches and processes one now.
   Decisions are in the audit log: action `DECISION`, entity `tender_classification`. Words that the
   rules should also take as software go in `include_more` in `config/keywords.yaml`.
   **Compliance Catalogue (FR-024, ADR 0018).** `.venv/bin/python src/manage.py compliance_catalogue load`
   makes version 1 from the 21 analysed tenders. It needs no census, and it adds the missing Compliance
   Register rows as unknown. `show [--method RFQ] [--level FIRM|INDIVIDUAL]` prints it, `export <file.xlsx>`
   writes the file for management (it shows our status, so keep it private), and
   `lead-time <KEY> "<text>" --by COMPLIANCE_OFFICER` fills in a usual lead time (a role, never a name).
   `refresh` counts again with the learned tenders; the beat job `catalogue.refresh` does it monthly
   (`schedule.catalogue_refresh`). Every list says who checked the analyses it comes from. To rebuild
   `src/tenderscout/catalogue/sample.yaml` after the synthesis changes, run
   `.venv/bin/python tools/catalogue_sample.py <path to the tender folder>`.
   **Method Checklists (FR-025, ADR 0019).** `.venv/bin/python src/manage.py method_checklists load` makes
   version 1 of the OPEN, RFP, RFQ, EOI and FRAMEWORK checklists from the 21 analysed tenders (T06 counts
   as an RFP, as the portal shows). Every Core or Common item becomes a Compliance Register key, unknown
   until answered. `show [METHOD]` prints them, `export Method_Checklists.xlsx` writes one sheet per
   method, and `rebuild` counts again with the learned tenders. The monthly `catalogue.refresh` job also
   rebuilds them and leaves a PENDING `checklist_changes` notification when an item joins, leaves or
   changes tier. The thresholds are `checklists.checklist_core_pct` and `checklist_common_pct` in
   `config/settings.yaml`. Checklists with fewer than 5 tenders say they are provisional, and every one
   says who checked its tenders. To rebuild `src/tenderscout/checklists/sample.yaml` after the synthesis
   changes, run `.venv/bin/python tools/checklist_sample.py <path to the tender folder>`.
   **Compliance Register (FR-026, ADR 0020).** `.venv/bin/python src/manage.py compliance_register show`
   prints every item with its status and dates. `tenderscout.compliance.comply(text, actor="OWNER")`
   carries out a `/comply` message and returns the reply; the Telegram bot passes it the text.
   To load the first values, write `compliance_status.yaml` **on the server only**, one line per item
   with what follows the key in `/comply` (`TAX_COMPLIANCE: true 30/06/2027`), and run
   `compliance_register import compliance_status.yaml --by OWNER`: it loads all lines or none, then
   deletes the file. The register is not encrypted until FR-048, so enter no real values before that.
   The 23:30 job leaves PENDING alerts `reminders.register_days_before` (30, 14, 3) days before a date,
   a monthly prompt for items without a date, and an alert when a pursued tender closes after a date.
   **Staff role profiles (FR-028, ADR 0021).** `tenderscout.compliance.staff(text, actor="OWNER")` carries
   out a `/staff` message and returns the reply; the Telegram bot passes it the text.
   `/staff PM-1 "Project Manager" bachelors 12 PMP=true PRINCE2=false available=true` makes or updates a
   profile, `/staff PM-1 available=false` changes only that, `active=false` retires it, and `/staff` lists
   them. Never type a name: who PM-1 is stays outside the bot. Like the register, the profiles are not
   encrypted until FR-048, so enter no real ones before that. `match_key_staff([KeyStaffNeed(...)])` gives,
   for each key position, the profiles in that role and what each one lacks.
   **Checklist answers and differences (FR-027, ADR 0022).** `tenderscout.checklists.checklist("/checklist
   RFQ")` gives the items with our ✅/❌/❓ and their buttons, and `press(button.data, actor="OWNER")` saves an
   answer in the Compliance Register; the Telegram bot shows and calls them.
   `compare(tender_id)` compares a tender's saved requirements with the checklist of its method, stores
   the New, Not required and Changed items in `tender_checklist_diff`, and returns the section for the
   e-mail. **Call it after a tender's requirements are saved**, and again before showing it. On the
   command line: `.venv/bin/python src/manage.py method_checklists answers RFQ` and `method_checklists
   tender <tender id>` (both print private data). "Not required" only means that no requirement that was
   read asks for the item, so a person still looks at the data sheet and the contract conditions.
   **Requirement extraction (FR-020, ADR 0023).** `tenderscout.extract.advance(tender_id)` puts the
   extraction and the missed-items check on the Claude queue and, once both are answered, saves the
   tender's requirements with a `source_citation` each. It returns WAITING, FAILED or DONE: call it after
   the documents are processed and again after the LLM worker ran (the pipeline of FR-042 will).
   Answered inputs are not asked again; a FAILED pass is asked again only with `retry=True`.
   `extract.is_verified(requirement)` is false when the snippet was not found on its page: show it as
   **[UNVERIFIED SOURCE — CHECK]**. A requirement with confidence below 0.6 needs a person's check;
   figures the snippet does not state are listed in `normalised["unconfirmed"]`. The LLM worker
   registers both passes. To measure the extractor on the golden fixtures with Claude, export
   `CLAUDE_CODE_OAUTH_TOKEN_FILE` and run `make evaluate LIVE=1 TENDERS=T04,T08` (subscription mode,
   dev database and Redis): the answers are written to `tests/golden/recordings/`, which `make check`
   measures (A5). Name the tenders: a live run over all 21 is refused. Tune on build tenders only;
   measure held-back ones once, with the finished prompts.
   **Method labels (FR-021, ADR 0024).** `tenderscout.methods.label_tender(tender_id)` reads the portal's
   method field (`tender.method`) and the processed documents, and stores the label in
   `tender.method_code` (and `is_invitation_only`). Call it after the documents are processed and again
   when they change (the pipeline of FR-042 will). It needs no Claude: word rules find the method in
   the invitation, data sheet, notice, addenda, e-GP cover and the first three pages of other parts,
   never in template text. When the documents name another method than the portal, the documents win
   and `MethodDecision.note` says so for the e-mail; the decision is also an audit row (`DECISION`,
   entity `tender`, `details.decision` `method`). Label, ACT NOW and invitation-only come from
   `config/methods.yaml`; a portal value that is not mapped there is named in the note, so add it to
   `portal_values`. A new wording is a new rule in `methods/cues.py` and a case in
   `tests/fixtures/methods/cases.json`.
   **Work-type triage (FR-074, ADR 0025).** `tenderscout.triage.triage_tender(tender_id)` runs after
   the method label and the extraction. It stores `tender.work_type` (what the tender really asks
   for), `nothing_to_build` (licences, support, hardware or a service), the supplier a direct
   procurement names (`named_supplier`) and the AGPO reservation the mandatory documents imply
   (`reserved_group`, `reserved_basis`). `digest()` lists the tenders kept out of the main queue with
   their reason and any low-priority "Confirm the method" note; `in_main_queue(tender)` is false for
   them, so they get no draft. Nothing is deleted: they stay searchable. No Claude: a new wording is
   a new rule in `triage/worktype.py` (or `supplier.py`) and a test in `tests/triage/`.
   **How to submit (FR-022, ADR 0026).** `tenderscout.submission.record_submission(tender_id)` runs
   after the documents are processed. It stores `tender.submission_method` (EGP, PHYSICAL, EMAIL or
   MIXED) and `submission_venue`, and the whole record with citations in a DECISION audit row (and
   `training_record.submission`). e-GP envelope and form names come from the pack; delivery venue,
   copies, envelope and label rules, soft copy and opening venue come from the documents' own
   sentences, and PPRA template text is never read. `how_to_submit_box(tender_id)` gives the lines
   of the email's "How to submit" box, with a warning when the entity usually submits another way
   (3+ earlier tenders, a majority). No Claude: a new wording is a new rule in
   `submission/rules.py` and a test in `tests/submission/`.
   **Eligibility and verdicts (FR-029, ADR 0027).** `tenderscout.eligibility.assess(tender_id)` runs after
   the triage, and again when the requirements, the register, the staff profiles or the closing date
   change. It holds every requirement against the Compliance Register, the staff profiles and the
   portfolio, and stores an `eligibility_assessment` (verdict, cited reasons in `summary`) with one
   `requirement_match` per requirement. Items nobody has answered are added to the register and make the
   tender NEEDS_REVIEW until someone answers (`/comply`). `notice_for(verdict)` says how the alert is
   marked and whether a draft goes with it. The confidence limit is
   `verdict.needs_review_below_confidence` in `config/settings.yaml`; lead times come from the
   Compliance Catalogue, so write them with the time first ("3 weeks"). No Claude. **A6 needs a
   person:** the Bid Manager gives a verdict on 20 live tenders in `tests/golden/verdicts.json` (its
   form is in `tests/eligibility/agreement.py`), and `make quality` compares them with the bot's.
   **Estimated Score and "Best chances" (FR-030, ADR 0028).** `tenderscout.eligibility.estimate(tender_id)`
   makes the verdict too, so call it in place of `assess`, and again when the scoring table or the
   portfolio changes. It marks us out of 100 with the tender's own points and stores one `tender_score`
   per lot: certain, assumed and waiting points, the pass marks, and each criterion with its citation.
   `as_text()` gives it in words. `set_assumed_share(tender_id, pct, by="BID_MANAGER")` changes the
   assumed share for one tender; the default and the star are `estimated_score` in
   `config/settings.yaml`. `best_chances()` ranks the open tenders. Points the bot cannot read wait for a
   person, so scores are low until the register, staff profiles and portfolio are filled in. No Claude.
   **Tender bundle (FR-031, ADR 0029).** `tenderscout.packs.build_bundle(tender_id)` makes the two ZIPs of
   §13.6 and `requirements_<ref>.xlsx`, stores them and records them in `tender_bundle`. Call it after the
   verdict, and again when anything of the tender changes: the same pack version is replaced.
   `<ref>_Portal_Documents.zip` holds the files the portal shows now, byte for byte, with their original
   names. `bundle.register.label(document.sha256)` gives the TD-ID for a citation, and
   `bundle.register.missing` the files that PPIP lists but the bot does not have. It needs the `S3_*`
   settings, and LibreOffice for PPIP's notice PDF. The bundle shows our verdict: for the team only. Code
   that stores a downloaded file outside `portals.downloads` must put its original name in the DOWNLOAD
   audit row (`details.name`).
   **Per-tender email (FR-032, ADR 0038).** The Celery task `notify.tender_email` with a tender's id sends its
   email: verdict and score, How to submit, checklist, every notice field, document register, requirements
   with citations and gaps, with the portal's files attached in parts of at most `EMAIL_MAX_MB`. Queue it
   when the tender's pipeline has finished, and when the ledger reports a cancellation (FR-042 will); asking
   twice is safe. A new version is a reply in the same thread with "What changed". Tenders with nothing to
   build go to the weekly digest instead. It is on when `NOTIFY_CHANNELS` has `email`. Receivers are the roles
   in `config/settings.yaml`; while none has an address, `ALERT_EMAILS` gets everything.
   To read emails without sending any, run `make mail` (Mailpit in podman, http://127.0.0.1:8025; staging
   points at it) and set `SMTP_HOST=127.0.0.1` and `SMTP_PORT=1025`. `tools/dev-mail.sh stop` stops it. The
   emails are kept in memory only. With it running, `.venv/bin/pytest tests/notify -m live` sends through it.
   An email that was interrupted is marked `UNKNOWN` in `notification` and never sent again: the owner is
   told, and a person looks whether it arrived.
   **Telegram bot (FR-043, ADR 0039).** The owner's private bot. Put `telegram` in `NOTIFY_CHANNELS` and set
   `TELEGRAM_BOT_TOKEN_FILE`, `TELEGRAM_OWNER_USER_ID` and `TELEGRAM_WEBHOOK_SECRET_FILE` (required, but not
   used while the bot polls). `.venv/bin/python src/manage.py telegram_bot --find-owner` prints the user ID.
   Then run `.venv/bin/python src/manage.py telegram_bot`: **one process per token**, and restart it after an
   update of the code. It needs the database, Redis and, for `/pack` and `/intake`, the `S3_*` settings.
   `/help` lists the commands that work; the others name the FR that brings them. Whoever builds one moves
   it from `LATER` to `commands()` in `telegram/commands.py`.
   To give e-GP files by hand, send `/intake <reference> id:<Tender ID>` and then the files, as files, up to
   20 MB each; `/intake done` ends it.
   The Celery task `notify.tender_telegram` with a tender's id posts its alert: the card with buttons and the
   portal-documents ZIP. Queue it beside `notify.tender_email` (FR-042 will); asking twice is safe. Other
   code leaves a `notification` row (`channel` `telegram`, `status` `PENDING`, `payload.text`) and the
   bot sends it. What was interrupted is marked `UNKNOWN` and not sent again.
   **Deadline Board (FR-044, ADR 0040).** The last message of the night: every open tender, the first to close on
   top, by email with a workbook and a calendar file, and pinned in Telegram. It needs Celery Beat and a
   worker. Beat looks every 5 minutes; the board goes once a night, when the portals are read and every
   tender is told, or at `DEADLINE_BOARD_CUTOFF` (06:30) with "STILL PROCESSING" rows. Receivers are the
   roles with `deadline_board: true` in `config/settings.yaml`; while none has an address, `ALERT_EMAILS`
   gets it. `/deadlines` shows it at any time. **Holidays gazetted at short notice, and Eid al-Adha, are not
   in the `holidays` package: add them to `deadline_board.extra_holidays` in `config/settings.yaml`.**
   **Monitoring and system alerts (FR-047, ADR 0041).** Beat starts `monitoring.check` every 5 minutes. It tells the
   owner (Telegram) and the System Admin (email) about a missed run, a working day without new tenders, unreadable
   documents, messages that fail and the Claude budget; halted or changed portals and Claude's limits are told where
   they happen. Give the System Admin's mailbox in `recipients.roles.SYSTEM_ADMIN.emails` on the server; without one
   `ALERT_EMAILS` gets the alerts. The limits are under `monitoring` in `config/settings.yaml`.
   **Run the default queue in a worker of its own,** not together with `crawl`, or the checks wait for a long crawl:
   ```bash
   .venv/bin/celery --workdir src -A config worker -Q crawl -c 1
   .venv/bin/celery --workdir src -A config worker -Q celery -c 1
   ```
   `.venv/bin/python src/manage.py metrics` serves the metrics for Prometheus on http://127.0.0.1:9464/metrics
   (`--port` for another port; never another address). Errors go to Sentry only when `SENTRY_DSN_FILE` is set; what
   is sent is listed in `common/error_tracking.py`. Any part of the bot raises an alert with
   `tenderscout.monitoring.alerts.raise_alert(...)`. FR-079's self-test calls `topics_failed()` there.
   **Security and private data (FR-048, ADR 0052).** Secrets are files read by path from `<NAME>_FILE`; on the
   laptop they live under `~/.config/tenderscout/` with mode 600 (a file of yours that others can read is
   refused). `common.secret_files.SecretReader` is the hook for a secret manager that gives no files. The
   Compliance Register, staff profiles, commitments, PE registrations, their audit rows and alerts are sealed
   with AES-256-GCM, so **`DATA_ENCRYPTION_KEY_FILE` is needed before `migrate`** (migration 0006 seals the rows
   that are there). Make the key once and keep a copy with the second admin (§16.1):
   ```bash
   umask 077; python3 -c "import base64,secrets; print(base64.b64encode(secrets.token_bytes(32)).decode())" \
     > ~/.config/tenderscout/data_encryption_key
   ```
   To rotate: put the new key on the first line and the old one below it, run
   `.venv/bin/python src/manage.py data_encryption rotate`, then remove the old line. `data_encryption check`
   says whether everything is sealed with the first key (counts only, never values). Tender documents are
   opened by `tenderscout.parser`: on servers in the `parser` container of `docker/compose.parser.yml` (no
   network, no secrets; `TENDERSCOUT_PARSER_SOCKET` is required there), on the laptop in a child process with a
   2 GiB address-space cap that also binds OCR and LibreOffice. Every file is first scanned by ClamAV at
   `TENDERSCOUT_CLAMD_ADDRESS`; without a scanner the servers refuse to read files ("scanner missing") and the
   laptop logs `scan.skipped` and goes on.
   **Deployment, CI/CD and backups (FR-049, ADR 0053).** Staging is this laptop: `make staging-up` deploys the
   checked-out `main` (clean tree only) with the Compose stack of `docker/compose.stack.yml` +
   `compose.staging.yml` in podman (podman-compose is in `.venv`), on 127.0.0.1 only; `make staging-down` stops it
   and keeps the data. It makes its own secrets in `~/.config/tenderscout/staging/` the first time; put the Claude
   token there as `claude_code_oauth_token` first. The bot is at https://tenderscout-staging.localhost:8443, Grafana
   at http://127.0.0.1:3001, staging's e-mails at http://127.0.0.1:8026. Beat backs up the database every night at
   01:15 (`backup` in `config/settings.yaml`) and proves each dump restores; `manage.py backup run|list|restore-check`
   does it by hand, `manage.py storage_setup` sets the bucket's versioning and retention, `manage.py staging_nights`
   measures A1. CI adds an image build, a staging deploy on push to `main` (once the laptop's runner exists) and a
   production deploy that only starts by hand and waits for a reviewer. **The owner's one-time GitHub setup, the
   restore steps and production's secret files are in `docs/deployment.md`.**
   Later FRs add their own setup steps here.
   `PYTHON=/path/to/python3.14 make check` picks another interpreter for the first `.venv`.
4. **Never commit secrets or private data.** `.env`, `compliance_status.yaml` and any exports are in `.gitignore`, and the CI secret scan blocks them (blueprint §12.3, §16).

### 3.1 `make check` (created in FR-001)

`tools/fr_commit.sh` calls `make check`. It must fail on any problem:

```makefile
check:
	ruff check .
	ruff format --check .
	mypy
	pytest --cov=src --cov-report=term-missing --cov-fail-under=85 -m "not live and not quality"

quality:        # slower AI-quality tests on the evaluation set (classifier, extraction, citations)
	pytest -m quality

evaluate:       # golden fixtures (FR-075, ADR 0009): recall, thresholds, citations, go-live checks
	python -m tenderscout.evaluation report     # recorded answers; make evaluate LIVE=1 asks Claude

live:           # optional live checks against real portals/Claude (never in CI)
	pytest -m live
```

The real `Makefile` runs these tools from `.venv/bin/`, creating `.venv` first if needed. `make quality`
and `make live` pass when no such tests exist yet (pytest exit code 5).

### 3.2 Tagging tests with their FR (created in FR-001)

Every test is tagged with the FR it belongs to, so one FR's tests can be run on their own:

```python
# tests/extract/test_citations.py
import pytest

@pytest.mark.fr("FR-020")
def test_item_without_snippet_on_page_is_marked_unverified(fake_llm, fixture_tender):
    ...
```

```python
# conftest.py (repo root)
def pytest_addoption(parser):
    parser.addoption("--fr", action="store", default=None, help="run only tests for this FR, e.g. FR-020")

def pytest_configure(config):
    config.addinivalue_line("markers", "fr(id): functional requirement this test belongs to")
    config.addinivalue_line("markers", "quality: AI quality test on the evaluation set")
    config.addinivalue_line("markers", "live: calls real external services; never run in CI")

def pytest_collection_modifyitems(config, items):
    fr = config.getoption("--fr")
    if not fr:
        return
    keep = [i for i in items if any(m.args and m.args[0] == fr for m in i.iter_markers("fr"))]
    config.hook.pytest_deselected(items=[i for i in items if i not in keep])
    items[:] = keep
```

Run one FR's tests with `pytest --fr FR-020`.

---

## 4. How the build is done: one FR at a time, test-first

The build follows **`docs/FR_REGISTER.md`**: 76 FRs in build order (53 in Release 1, 15 in Release 2, 8 in Release 3), **840 checklist items** in total. FR-071 to FR-075 and FR-079 were added later and are listed where they must be built, so follow the order of the register, not the numbers. FR-076 to FR-078 are reserved for proposals not yet approved.

### 4.1 Which FR to work on

- Work on **one FR at a time**.
- For Release 1, take the critical path in `docs/RELEASE-1-BUILD-PLAN.md` first.
- Otherwise the next FR is the **first TODO FR in the register whose dependencies are all DONE**. `python tools/progress.py` prints it as "Next FR".
- With two developers, each takes the next available FR. Never work on the same FR as someone else, and never skip ahead past an available FR without the tech lead's agreement.

### 4.2 What an FR looks like in the register

```
##### FR-020: Requirement extraction with citations and validation

**Status:** TODO · **Release:** R1 · **Blueprint:** §10.1–10.5, §13.5 · **Depends on:** FR-019, FR-005 · **Go-live check:** A5, A13

*Tests to write first (TDD):*
- [ ] Test: Every extracted item has source_document, source_page and source_snippet
- [ ] Test: Snippet not found on the page (fuzzy < 0.9) → item kept and marked UNVERIFIED
...
*Definition of done:*
- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; ruff and mypy clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-020: <title>` with this FR's checklist ticked and status set to DONE
```

Read the FR's **Blueprint** sections before you start. The tests listed are the **minimum**; add more if the blueprint section needs them.

### 4.3 The TDD cycle for each FR

| Step | What you do | Tick |
|---|---|---|
| 0. Start | `python tools/progress.py --start FR-020`. This is refused if dependencies aren't DONE. Status becomes `IN PROGRESS`. | — |
| 1. Red | Write each listed test (tagged `@pytest.mark.fr("FR-020")`). Run `pytest --fr FR-020` and confirm each **fails for the right reason** (not an import error). | Each `Test:` box as it is written and failing, then **Red** |
| 2. Green | Write the **minimum** code that makes the FR's tests pass. Nothing beyond the FR. | **Green** |
| 3. Regression | `make check`: whole suite, ruff, mypy, coverage ≥ 85% on new code. | **Regression** |
| 4. Refactor | Clean up names, duplication, function size. Re-run `make check`. | **Refactor** |
| 5. Acceptance | If the FR lists a go-live check (e.g. A5), demonstrate it and write the result under the FR (date, evidence: test output, screenshot, numbers). If none is listed, write "n/a". If it needs parts not built yet, record it as PENDING in `docs/ACCEPTANCE.md` (blueprint J.3). | **Acceptance** |
| 6. Docs/config | Update `config/*.yaml`, `.env.example`, runbook or this README if behaviour or setup changed. | **Docs/config** |
| 7. Complete + commit | `tools/fr_commit.sh FR-020` (§5). | **Commit** (ticked by the script) |

To tick a box, change `- [ ]` to `- [x]` in `docs/FR_REGISTER.md`.

### 4.4 Testing rules

- **No live services in unit tests.**
  - **Portals:** test against **recorded fixtures** in `tests/fixtures/{ppip,egp}/`.
  - **Claude:** use the **fake `LLMClient`** (built in FR-005), which returns recorded responses.
  - **Email/Telegram/storage:** use fakes or local containers.
- **Recording portal fixtures:** use `HEADLESS=false` and the crawler's HAR/response capture. Follow the access rules in blueprint §3.1 (human pacing, no CAPTCHA bypass, no login, stop on 403/429). Save only what the test needs, and strip personal data such as supplier email addresses before committing a fixture.
- **AI quality** (classifier recall/precision, extraction recall, citation accuracy) is tested with `make quality` on the evaluation set (§19.1). Where an FR states a target (e.g. "≥ 90% mandatory recall"), it must be met before the FR is DONE.
- **Live checks** (`make live`, e.g. A1, A22) are run deliberately, never in CI, and recorded under the FR's Acceptance item.
- **Bugs found later:** write a failing test first, then fix it, and commit as `FR-020 fix: <what>` against the FR it belongs to.

---

## 5. Marking an FR complete and committing locally

When every box except **Commit** is ticked:

```bash
tools/fr_commit.sh FR-020
```

The script:

1. runs `progress.py --check FR-020` and **refuses** if any other box is unticked;
2. runs `make check` and **refuses** if anything fails;
3. runs `progress.py --done FR-020`, which sets the status to `DONE` and ticks **Commit**;
4. stages everything and makes **one local commit**: `FR-020: Requirement extraction with citations and validation`, with the progress line in the message body;
5. prints the new project progress.

Then start the next FR (§4.1).

**Rules:**

- **An FR is DONE only when every checklist item is ticked.** No partial DONE.
- **Partial work** can be committed as `WIP FR-020: <what>`. The status stays `IN PROGRESS`.
- **Blocked?** If you can't continue (portal change, missing decision, missing credential), set the status to `BLOCKED` in the register, write a one-line reason under the FR, tell the tech lead, and take the next available FR.
- **Never edit an FR's tests or scope to make it pass.** Changes need the tech lead's approval, noted under the FR.
- **Commits are local.** Push to the shared repository according to team policy (e.g. after each DONE FR, or at the end of the day). CI runs on push (blueprint §18.2).
- **Commit message format:** `FR-0xx: <title>` for a completed FR · `WIP FR-0xx: <what>` for partial work · `FR-0xx fix: <what>` for a later fix.

---

## 6. Progress: percentage done for the whole project

```bash
python tools/progress.py
```

```
TenderScout build progress
  Overall (checklist items):  37.4%  (314/840)
  FRs complete:               35.5%  (27/76)
  R1:  52.1% of items, 27/53 FRs done
  R2:   0.0% of items, 0/15 FRs done
  R3:   0.0% of items, 0/8 FRs done
  In progress: FR-026 Compliance Register (true/false, dates, figures) and /comply (6/12 items)
  Next FR:     FR-028 Staff role profiles and /staff
```

*(Figures illustrative.)*

- **Overall %** = ticked checklist items ÷ all checklist items. It moves with every test written and every step finished.
- **FRs complete** = DONE FRs ÷ 76.
- **Per release:** use the R1 line to check the 1 January target.
- A **WARNING** line appears if an FR is marked DONE with unticked items. Fix it immediately.

The same report goes to the bot owner on Telegram every evening at 18:00 during the build, while the bot is running, and whenever they ask with `/buildprogress`.

### `progress.py` commands

| Command | What it does |
|---|---|
| `python tools/progress.py` | Print the progress report |
| `python tools/progress.py --start FR-0xx` | Set an FR to IN PROGRESS (refused if dependencies aren't DONE) |
| `python tools/progress.py --check FR-0xx` | Exit with an error if any box other than Commit is unticked (used by `fr_commit.sh`) |
| `python tools/progress.py --done FR-0xx` | Set an FR to DONE and tick Commit (only if the checklist is complete). Normally run via `fr_commit.sh` |

---

## 7. Where things are in the blueprint

| You are working on | Read |
|---|---|
| Portal rules (pacing, no CAPTCHA, stop conditions) | §3.1 |
| What the portals return (endpoints, fields) | §4 |
| Architecture, stack, Claude subscription vs API key, Claude-light | §5, §5.4, §5.4.2 |
| Portal adapters, document processing | §6 |
| Database tables | §7 (plus tables defined next to their features) |
| Schedule, read-once, recovery, training, first night | §8 |
| Classification, registration calls, website checks, procurement methods | §9 |
| Requirement extraction and citations | §10, §13.5 |
| Verdicts, gaps, RFQs, auto-Watch, **Estimated Score** | §11 |
| Compliance Register, staff profiles, portfolio/GitHub | §12 |
| Drafts, bundle, submission checklist, letters, library | §13 |
| Email, Telegram, Deadline Board, reminders | §14 |
| Training outputs, catalogue, checklists, RFQ targets, Buyer Map | §15, §15.11 |
| Security, operations, deployment, costs | §16–§18 |
| Tests, acceptance checks A1–A45 | §19 |
| Releases and delivery plan | §20 |
| Environment variables | Appendix B |
| Keyword lists | Appendix C |
| FR register and build rules | Appendix J (and `docs/FR_REGISTER.md`) |

---

## 8. Releases and deadlines

| Release | FRs | Target |
|---|---|---|
| **R1: go-live** | FR-001 – FR-045, FR-047 – FR-049, FR-071 – FR-075 | Production deploy 31 Dec 2026; first nightly run **00:00, 1 Jan 2027** |
| **R2** | FR-046, FR-050 – FR-062, FR-079 | 15 Jan 2027 |
| **R3** | FR-063 – FR-070 | 28 Feb 2027 |

Key dates inside R1:
- training census by **15 Dec**;
- Compliance Catalogue, Method Checklists, **Buyer Map and Registration Plan**, RFQ Target List and Submission Methods Report v1 by **18 Dec**;
- pilot on staging **21–30 Dec**.

If the R1 percentage shows the target is at risk (check around 18 Dec), follow "If R1 slips" in blueprint §20.1. Telegram topics and the dashboard have already moved to R2.

---

## 9. Do and don't

**Do**
- Read the FR's blueprint sections before writing tests.
- Keep portal access polite and read-only (§3.1).
- Keep every extracted requirement linked to its document, page and snippet.
- Commit each completed FR locally with `fr_commit.sh`.

**Don't**
- Don't log into e-GP, submit bids, solve CAPTCHAs or rotate IPs.
- Don't store certificates, staff names/CVs or client contact details anywhere: database, files, fixtures or Git (§12.3).
- Don't give Claude tools (file, shell or web) inside the bot (§5.4).
- Don't call Claude for work the stored knowledge can do: after training the bot runs in **Claude-light** mode, using rules, the pattern library and the local classifier first, and Claude only for unmatched text, unusual scoring tables, drafts and questions (§5.4.2). Every pipeline step must also work with `LLM_PRODUCTION_MODE=off` and produce a "Partial analysis".
- Don't reuse Claude sessions: every task is a fresh `claude -p` call (never `--continue`/`--resume`) or a single stateless API request, with only the chunks it needs. Save each task's result to `llm_task` before starting the next, so the bot can resume after a usage limit or crash (§5.4.1).
- Don't call real services in unit tests.
- Don't mark an FR DONE with unticked boxes, or change its checklist to make it pass.

---

## 10. Who to ask

| Topic | Contact |
|---|---|
| Scope, FR changes, blocked FRs | Tech lead |
| Telegram bot, decisions, training census exclusions | Bot owner |
| Compliance Register answers, checklist true/false answers | Compliance Officer / Bid Manager |
| Portal behaviour changes, credentials, hosting | System Admin |
