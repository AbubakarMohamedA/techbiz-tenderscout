# ADR 0031: PPIP adapter: active tenders, details and documents

- Status: Accepted
- Date: 2026-12-15 (FR-009)

## Context

FR-009 builds the PPIP adapter on FR-008's engine (blueprint §4.1, §6.2.2). The blueprint leaves
some things open. It names a "detail" step, but the PPIP detail page was never recorded, and the list
JSON already holds every field of §4.1.2, documents included. Its category gate (FR-013), software
classifier (FR-017), cross-portal merge (FR-014) and change detection (FR-015) come later, yet
documents need a `tender` row. §4 says to "alert on changes and fall back to the DOM", while §6.2.1
calls a sudden change of response shape a stop condition. The tender JSON also holds the publishing
officer's name, phone, e-mail and ID number, and the names of bidders. And the build has to make
sure that no test ever reaches the real portal.

## Decision

1. **Listing.** `PpipAdapter` opens `/tenders`, then fetches `/api/active-tenders?perpage=50&page=N&
   sortby=published_at&order=desc` from inside the page (`browser.visit`). It reads the answer from
   the captured traffic. Paging stops after the last page, or at the first page whose tenders were
   all published before the last successful MAIN or CATCH_UP run started, minus 2 days
   (`last_success`). That page is not passed on.
2. **No detail page.** `fetch_detail` opens nothing. It records the tender: a `tender` row and a
   `tender_source` row (`PPIP`, `ocid`). The source row keeps the record without personal data, and
   the procuring entity is matched by PPIP's id, else by its upper-cased name. Only `terminated`
   ever changes `status` (to `CANCELLED`). The FR-014 merge and the FR-015 fingerprint come later.
3. **Times.** `close_at` and `published_at` must have the form `YYYY-MM-DD HH:MM:SS`. They are read
   as Africa/Nairobi local time and kept as aware datetimes. Any other form counts as drift.
4. **Shape.** Pydantic models check each answer. If the page envelope is wrong, has no JSON or
   cannot be found (404), or none of the page's tenders can be read, that is a stop condition
   (`RESPONSE_SHAPE`): the run is HALTED and the owner and System Admin are alerted. If only some
   tenders cannot be read, they are left out, and the run sends one `portal_schema_drift` alert
   listing where (for example `page 1: data[1].close_at: missing`). Alerts give field names, never
   values from the page. There is no DOM fallback for PPIP: its list page is drawn from this same
   JSON.
5. **Documents.** `fetch_documents` downloads every `documents[].url` through `browser.download`,
   with `portal_doc_id` set to PPIP's document id, so no file is fetched twice (R8). If a file
   fails or is on another site, that is logged and counted, and the other files still come.
   PPIP's type codes become `NOTICE` and `TENDER_DOCUMENT`; anything else becomes `OTHER`.
6. **Which tenders.** `active_work(since, wanted)` records a tender and fetches its documents only
   when `wanted(stub)` says so. The nightly default, `nothing_yet`, wants none. Until FR-013 and
   FR-017 plug in there, the main run reads and counts the list only. It writes no tender rows and
   downloads nothing, because §6.2.2 drops other categories "before any further work". PPIP's
   history and midday runs stay `SKIPPED`.
7. **Privacy.** `ppip.privacy.scrub` removes officers' accounts, contact fields, bidders,
   directors, subscribers and team members. It is applied to every stored record and to the test
   fixtures, which `tools/ppip_fixtures.py` makes from the recorded samples. That tool stops if an
   e-mail address or phone number is left.
8. **No portal in tests.** The test settings set `PORTALS_LOOPBACK_ONLY = True`. `crawl()` then
   refuses any address other than 127.0.0.1, before storage or Chromium start. This also covers
   Celery workers that tests start, so FR-007's worker test now records PPIP's main run as FAILED.
9. **Download bursts in tests.** Chromium will not start an 11th download within about one second.
   Production paces at 3 s or more (R1, enforced by `Pacer`), so it never reaches that limit. The
   tests fake the pacing, so the PPIP tests make each fake wait last 0.12 s for real
   (`Clock.real_s`).

## Consequences

- The night run reads PPIP's list and counts what it sees from the first night. Tender rows and
  documents start when FR-013 and FR-017 supply `wanted`. A4 cannot be shown before then.
- The high-water mark counts runs that read only the list. When FR-013 starts recording tenders,
  its first night has to read all pages (`since=None`). Otherwise tenders published more than two
  days before that night would be missed.
- If a single tender cannot be read, the run is not lost: the owner hears about it once per run.
  A changed page shape halts PPIP for the night, and the catch-up runs (FR-016) try again.
- FR-011 can reuse `TenderStub`, `TenderDetail`, `store_tender` and the drift alert.
