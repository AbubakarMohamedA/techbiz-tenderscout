# Go-live checks

The result of each check in blueprint §19.2. Every check starts as **NOT RUN**.

- **PASSED**: demonstrated against the target, with date and evidence.
- **PENDING**: the FR is built, but the check needs something that is not there yet. Say what it waits for.
- **FAILED**: run and did not meet the target.

**A pending check is not a pass.** Go-live needs every check that has an R1 FR to be PASSED. Checks A2, A5, A13 and A31 also need the analysed tenders to be checked by a person first (§8.3.3).

| Check | What | FRs | Release | Status | Date | Evidence, or what it waits for |
|---|---|---|---|---|---|---|
| A1 | Both portals crawled successfully on 5 consecutive nights in staging | FR-009, FR-011, FR-049 | R1 | PENDING | 2026-12-15 | PPIP adapter built (FR-009): the main run reads the active list, tested end to end on recorded answers served from 127.0.0.1. e-GP adapter built (FR-011): the main run reads the whole Active tab, tested in a visible Chromium on a copy of the pages with recorded answers (2026-12-16). Waits for staging (FR-049) and five real nights |
| A2 | Software classifier recall / precision | FR-075, FR-017 | R1 | PENDING | 2026-12-15 | Harness built (FR-075, `make evaluate`). Waits for the classifier (FR-017), 200 labelled titles (§9.4) and a person's check of the 21 fixtures (0 of 21 done) |
| A3 | Closing date captured correctly | FR-009, FR-011, FR-072 | R1 | PENDING | 2026-12-15 | PPIP part built (FR-009): all 110 recorded PPIP tenders (3 pages of 15 Dec 2026) give `close_at` in Africa/Nairobi time, equal to the portal's text (`tests/portals/test_ppip_parse.py`). e-GP part built (FR-011, 2026-12-16): the closing dates of all 20 recorded list rows are read, and those of all 5 recorded notices equal the pages' text (`tests/portals/test_egp_parse.py`); stored as facts that cite the notice. Waits for the choice between sources (FR-072) and the test set |
| A4 | All listed documents downloaded for software tenders | FR-009, FR-011, FR-071 | R1 | PENDING | 2026-12-15 | PPIP download built (FR-009): 24 of 24 listed documents of a recorded page downloaded, each once; none again on a second run (local site). e-GP download built (FR-011, 2026-12-16): by click, each file once per version of its notice (local copy of the site, stand-in files). Waits for the choice of software tenders (category gate FR-013 built 2026-12-16: kept tenders are recorded; the classifier FR-017 still to come), the pack reader (FR-071) and a real run |
| A5 | Mandatory requirement extraction recall | FR-075, FR-020 | R1 | PENDING | 2026-12-15 | Harness built (FR-075, `make evaluate`). Waits for the extractor (FR-020) and a person's check of the 21 fixtures (0 of 21 done) |
| A6 | Eligibility verdict agrees with bid manager review | FR-029 | R1 | NOT RUN | | |
| A7 | Alerts with attachment delivered on Telegram and email (WhatsApp if approved by then) | FR-032, FR-043 | R1 | NOT RUN | | |
| A8 | Telegram commands working; bot answers only the owner | FR-043 | R1 | NOT RUN | | |
| A9 | Historical readiness (§15.6) | FR-023 | R1 | NOT RUN | | |
| A10 | Tenders published by 23:59 are notified by the end of the following night's run | FR-032 | R1 | NOT RUN | | |
| A11 | Audit log complete for a sample of 10 tenders | FR-004 | R1 | PENDING | 2026-12-15 | Audit log built (FR-004): writer, register changes, history by tender. Waits for ten processed tenders, so for the FRs that crawl, download, extract, decide and send to record their actions (from FR-009 on) |
| A12 | Backup restore tested | FR-049 | R1 | NOT RUN | | |
| A13 | Citation coverage: every requirement and every number in the draft has a source | FR-075, FR-072, FR-020, FR-054 | R1/R2 | PENDING | 2026-12-15 | Harness built (FR-075) for extracted requirements. Waits for FR-020, FR-072, the draft (FR-054) and a person's check of the 21 fixtures (0 of 21 done) |
| A14 | Citation accuracy on a manual spot-check of 50 citations (right document, page and clause) | FR-054 | R2 | NOT RUN | | |
| A15 | Pipeline completes end-to-end with GitHub **disconnected** | FR-050 | R2 | NOT RUN | | |
| A16 | Per-tender email contains link, all notice fields, all portal documents (verified against portal list) and dra... | FR-031, FR-032 | R1 | NOT RUN | | |
| A17 | Each tender has its own topic **in the owner's private bot chat** with all documents, draft and updates; messa... | FR-079 | R2 | NOT RUN | | |
| A18 | Deadline Board email is sent after the last per-tender email of the run, lists every open tender, sorted earli... | FR-044 | R1 | NOT RUN | | |
| A19 | Simulated failure of one portal at 00:00 is recovered by a catch-up run; no tender published in the gap is mis... | FR-016 | R1 | NOT RUN | | |
| A20 | Every draft has a submission checklist matching the tender's method (e-GP forms/envelopes or physical venue/co... | FR-054 | R2 | NOT RUN | | |
| A21 | Lots detected and assessed separately; EOI→RFP and re-advertised links found on a test set | FR-060 | R2 | NOT RUN | | |
| A22 | Same results (within tolerance) in `subscription` and `api_key` modes on the extraction evaluation set | FR-005 | R1 | NOT RUN | | |
| A23 | No company certificates, staff names or CVs are stored anywhere in the bot, its storage or Git; compliance sta... | FR-026, FR-048 | R1 | NOT RUN | | |
| A24 | `/ask` answers cite their sources, and say "not stated in the documents" when the answer isn't there | FR-058 | R2 | NOT RUN | | |
| A25 | Every RFQ is labelled invitation-only with our registration status with that entity | FR-055 | R2 | NOT RUN | | |
| A26 | Supplier-registration calls with an ICT/software category are detected in any category and alerted as HIGH PRI... | FR-056 | R2 | NOT RUN | | |
| A27 | RFQ Target List v1 produced from all learned RFQs and registration calls, with ranking and registration status | FR-039 | R1 | NOT RUN | | |
| A28 | Website check on 10 entities: official domain correct (or owner asked), registration info and fees reported **... | FR-040 | R1 | NOT RUN | | |
| A29 | Website check never submits forms, logs in or exceeds the page limit | FR-040 | R1 | NOT RUN | | |
| A30 | Undecided ELIGIBLE tenders become "Watch (auto)" and get reminders; a person's decision replaces it and is nev... | FR-035 | R1 | NOT RUN | | |
| A31 | Method identified and labelled correctly on a test set covering at least 8 methods; EOI drafts, stage-1 drafts... | FR-075, FR-021, FR-059 | R1/R2 | PENDING | 2026-12-15 | Harness built (FR-075) for method labels. Waits for FR-021, FR-059, test tenders for more methods (the 21 cover 6 method codes, the check needs 8) and a person's check of the 21 fixtures (0 of 21 done) |
| A32 | Training Census counts every software tender since 1 July 2025 (checked by hand against both portals for one m... | FR-018, FR-023 | R1 | NOT RUN | | |
| A33 | Every tender email has a "How to submit" box (channel, deadline, venue or e-GP steps, copies, labelling) with ... | FR-022, FR-032 | R1 | NOT RUN | | |
| A34 | Each tender shows its method checklist with true/false answers, and correctly lists New / Not required / Chang... | FR-025, FR-027 | R1 | NOT RUN | | |
| A35 | Estimated score computed from the tender's own scoring table with citations for every criterion; certain vs as... | FR-073, FR-030 | R1 | NOT RUN | | |
| A36 | First night: emails only for tenders scoring ≥ 70 (mandatory PASS) or closing within 7 days; all others archiv... | FR-033 | R1 | NOT RUN | | |
| A37 | Addendum on a SUBMITTED tender produces a ⚠ CHANGED AFTER SUBMISSION alert showing what changed | FR-062 | R2 | NOT RUN | | |
| A38 | Holiday/weekend warning shown when closing or clarification deadline falls on or right after one | FR-044 | R1 | NOT RUN | | |
| A39 | Donor-funded tenders labelled with the donor and get the donor checklist | FR-061 | R2 | NOT RUN | | |
| A40 | Drafts use approved library sections where they fit and cite the library version | FR-053 | R2 | NOT RUN | | |
| A41 | Simulated usage limit in the middle of a 20-tender run: tasks marked WAITING_LIMIT, owner told the resume time... | FR-005 | R1 | NOT RUN | | |
| A42 | Every Claude call is a fresh session (no `--continue`/`--resume`, new empty temp directory, no prior conversat... | FR-005 | R1 | NOT RUN | | |
| A43 | Light mode: mandatory recall ≥ 90% and Claude tokens per tender ≥ 70% lower than full mode on the evaluation s... | FR-071, FR-042 | R1 | NOT RUN | | |
| A44 | With Claude off (or paused), every tender email is still sent as "Partial analysis" listing what wasn't checke... | FR-042 | R1 | NOT RUN | | |
| A45 | Buyer Map v1 delivered 18 Dec: all entities with software tenders since 1 July 2025, methods, registration-nee... | FR-041 | R1 | NOT RUN | | |
