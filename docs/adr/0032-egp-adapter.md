# ADR 0032: e-GP adapter: active list, notices and documents

- Status: Accepted
- Date: 2026-12-16 (FR-011)

## Context

FR-011 builds the e-GP adapter on FR-008's engine (blueprint §4.2, §6.2.3) under e-GP's conditions
(§3.1.1). The recordings of 15 December 2026 show things the blueprint does not settle:

- "Go Back" on a notice always shows page 1 of the list.
- A list answer does not say which page it holds; only the request does.
- The list shows when submission starts, not when a tender was published.
- *Download Document* is on the list row, not on the notice. e-GP gives files no id.
- None of the five recorded notices has attachments.

The category gate (FR-013), the classifier (FR-017), change detection (FR-015) and the choice
between sources (FR-072) come later.

## Decision

1. **One typed address.** The adapter opens `/tender` and clicks everything else. `goto` refuses
   addresses with a hash (`before-view-tender-notice`, `before-tender-opening-report`). When a notice
   page fails, the engine reloads it, as a person would; the address is still the portal's own.
2. **Paging.** "Next" goes to the next page, "Go to page" to any other. A retry always uses "Go to
   page", because "Next" could skip a page. An answer counts only if its request asked for that page
   of the Active tab (`ApiResponse.sent`). No such answer, or an empty page before the last one, is a
   stop condition (`RESPONSE_SHAPE`).
3. **The whole Active tab, every night.** The list gives no publication time, so `since` cannot end
   the paging. That is 98 pages (977 tenders), about 9 minutes of pacing at 3–8 s.
4. **Finding a row again.** The adapter remembers each tender's list page and looks there, then one
   page on, then one page back. A tender that is gone is logged, and the run goes on.
5. **The notice wins over the list** for dates, category, method and title. The JSON of
   `get-tender-details` is read first; if it is not understood, the page's own labels and values are
   read and the owner gets the drift alert. If neither can be read, the run is HALTED.
6. **Facts.** Closing, opening and clarification dates, category and method become `tender_fact` rows
   with `source_kind` `PORTAL_NOTICE` and precedence 2 (below an addendum, §7.1). Each has a
   `source_citation` to the saved notice PDF with the label and value as shown; `page` stays empty.
   There is one row per key, updated when the notice changes. `is_chosen` is left to FR-072.
7. **No closing date.** The tender is kept. The fact is `NOT_STATED` and one `open_question`
   (`MISSING`, `closing_at`) is opened, and answered when a later notice has the date.
   `tender.closing_at` then shows the list's end date, if there is one. An unreadable date is treated
   the same way and also alerts.
8. **Each file once.** Keys are made from the Tender ID and a hash of the notice's data
   (`41495:document:<hash>`). The PDF and the files are fetched again only when the notice changed, for
   example after an extension. Equal bytes are stored once (ADR 0030).
9. **PDF in a visible window.** `page.pdf()` works in the visible Chromium 160 used here, so no headless
   browser is needed. The PDF goes to `notices/egp/{tender_id}/{timestamp}.pdf`.
10. **Attachments on a notice.** Any link or button there that says "download" is clicked. This is
    tested with a made-up notice only.
11. **Off switch.** `EGP_ENABLED=false` keeps the schedule from starting e-GP, and `read_active` checks
    it too, so no other caller can go around it.
12. **Shared code.** `portals/shapes.py` (checking answers) and `portals/wanted.py` (which tenders are
    recorded) were taken out of the PPIP adapter. As for PPIP, `nothing_yet` is the default.
13. **Privacy.** The contact person and heads of procurement are removed before a notice is kept.

## Consequences

- From the first night the main run reads the whole Active list and counts it. Tender rows, notices
  and documents start when FR-013 and FR-017 supply `wanted`.
- A wanted tender on page N costs about five paced actions: page N, notice, back, page N, document.
- If a tender closes while the list is being read, the next row can move up to a page already read.
  That tender is seen the next night.
- **To check on the first real run:** the hash route after a reload, an attachment on a notice if one
  turns up, and whether any notice field changes every night (it would fetch that file again).
- The tests click through a small copy of the pages (`tests/portals/egp_app.html`). The same selectors
  were also run once, offline, on the recorded real pages: all 20 rows and five notices were read.
- The FR-011 tests add about four minutes to `make check`.
