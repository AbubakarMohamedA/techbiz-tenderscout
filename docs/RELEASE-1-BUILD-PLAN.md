# Release 1 build plan: ready for 00:00 on 1 January 2027

Written 15 December 2026, for blueprint v3.0. The specification is `blueprint.md`; progress is tracked in `FR_REGISTER.md`.

## Where we stand

- Release 1 has **53 FRs and none is started**. There is no application code yet.
- The tender email, Deadline Board and deployment need **37 of the 53**. The longest chain is **12 FRs**, which must be built one after another however many people or sessions work in parallel.
- The other 16 R1 FRs can follow without delaying the first email.
- **The full R1 scope is at high risk.** Build the 37 first.

## Dates, worked back from go-live

Go-live check A1 needs five good staging nights in a row, and A18 needs the board on five nights. The last five nights before the 31 December deployment start at 00:00 on 27, 28, 29, 30 and 31 December. So **the whole nightly path must run on staging by the evening of 26 December**. There is no spare night: if one fails, A1 and A18 cannot be met by go-live.

*Owner's decision, 17 Dec 2026: the five staging nights are waived (A1 waived; A18's five-night part waived). Stage 5 starts with its FRs straight away. The portal readers have not yet run against the live sites.*

These dates are targets worked back from that limit, not estimates. Nobody has measured how long one of these FRs takes. Compare the plan with reality after stage 1 and re-plan then.

| Stage | Done by | FRs, in order | Result |
|---|---|---|---|
| 1. Base | 17 Dec | FR-001, FR-002, FR-003, FR-075, FR-004, FR-007 | Skeleton, database, storage, test fixtures, audit log, scheduler |
| 2. Two tracks | 20 Dec | **Documents:** FR-005, FR-006, FR-019, FR-071, FR-072, FR-073. **Portals:** FR-008, FR-009, FR-011 (e-GP adapter: visible Chromium, human-like browsing, blueprint §3.1.1), FR-080 (e-GP manual intake, fallback), FR-013, FR-014, FR-015, FR-017 | Reads real packs; finds tenders on both portals |
| 3. Understanding | 23 Dec | FR-020, FR-021, FR-074, FR-022, FR-024, FR-025, FR-026, FR-028, FR-029 | Requirements, method, work type, how to submit, verdict |
| 4. Output | 26 Dec | FR-027, FR-030, FR-031, FR-032, FR-043, FR-044, FR-047, FR-048, FR-049 | Email, board, Telegram alerts, staging server |
| 5. Pilot | 27–31 Dec | In order: FR-016, FR-045, FR-034, FR-035, FR-033 (the five staging nights were waived by the owner on 17 Dec 2026) | Fixes, catch-up runs, reminders, first-night mode |
| 6. Deploy | 31 Dec | Production deployment and smoke test | First run at 00:00 |
| 7. After the pilot path | When people are free | FR-010, FR-012, FR-018, FR-023, then FR-036 to FR-042 | Census and learning, reports, website checks, light mode |

FR-016 (missed-run recovery) and FR-033 (first-night mode) matter on the first night, so they come first in stage 5.

## What needs a person

Code cannot replace these, and several block a stage.

| # | Needed | Blocks | By |
|---|---|---|---|
| 1 | Read and file both portals' terms of use (blueprint rule R6) | Any live portal access | 16 Dec |
| 2 | By hand in your own browser (blueprint §3.1.1), save five live e-GP notice pages, and look up the real category of the nine goods-type sample tenders (T06, T07, T09, T10, T11, T15, T16, T19, T21) | FR-011, FR-013 | 17 Dec |
| 3 | Check the 21 analyses, starting with T21, T12, T08, T04 (blueprint §8.3.3) | Passing A2, A5, A13, A31 | First four by 20 Dec |
| 4 | Create the staging Telegram bot, the test mailbox and the staging server | FR-032, FR-043, FR-049 | 22 Dec |
| 5 | Fill in the Compliance Register (yes/no, dates, figures) and staff role profiles | Correct verdicts and scores | 26 Dec |
| 6 | Production mailbox, server, backups and an organisation Claude API key with a spend limit | Go-live | 29 Dec |

Start ICT Authority accreditation and ODPC registration now if we do not hold them: ICTA accreditation appears in 6 of the 21 tenders and ODPC registration in 4.

## Decisions still open

1. **Outputs due on 18 December.** The Compliance Catalogue and Method Checklists can be issued on time from the 21 tenders. The **RFQ Target List, Buyer Map and Submission Methods Report cannot**: they need crawled data, and the crawlers do not exist. *Recommended:* move them to January, after go-live. This also moves checks A27, A32 and A45, which today are go-live checks.
2. **Fallback if stage 4 is late.** The smallest useful go-live is 29 FRs plus FR-075: both portals, documents, closing date with source, method and work type, mandatory list with citations, how to submit, one email per tender and the board by email. It leaves out the checklist answers, the estimated score and Telegram. The blueprint lists the checklist and score as "never cut", so this needs explicit approval. *Recommended:* decide on 23 December, from actual progress.
3. **The other proposals** in `tender/synthesis/BOT-REQUIREMENTS-DELTA.md`: the remaining corrections and FR-076 to FR-078. They are not approved and not in this plan. The R1 test lines in its section 6.3 are the most useful: hidden AGPO reservations, certificate freshness rules and paper originals on e-GP tenders.

## How to work

- One FR at a time per person or session, tests first (README §4). Finish with `tools/fr_commit.sh`.
- In stage 2 the two tracks can run side by side. Only one track may change the database schema at a time.
- Run `python3 tools/progress.py` each evening and compare it with the table above.


## Change on 15 December 2026: e-GP

e-GP's terms forbid automated access (blueprint §3.1.1). Release 1 reads PPIP automatically and takes e-GP tenders by **manual intake**: a person downloads them each working day and gives them to the bot. FR-012 and the e-GP light history wait for the National Treasury's answer.

Later the same day e-GP gave our organisation an exception by phone: the bot may read e-GP if it browses like a person in a visible (not headless) Chromium window. FR-011 is built as planned; it is on by default. Manual intake stays as the fallback.
