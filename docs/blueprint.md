# TenderScout — Automated Software-Tender Intelligence Bot

## System Blueprint and Developer Build Specification

| Item | Detail |
|---|---|
| Document type | System blueprint / technical build specification |
| Owner | TechBiz Africa: Engineering |
| Audience | Developers building the system, technical lead, bot owner, bid/proposal team, management (summary below) |
| Implementation language | **Python 3.14** with **Django 6.1** (decided) |
| Version | **3.1 (for build)**: built on Django, starting from the tested K09 kit. 3.0 brought in changes from 21 real tenders. Version history in Appendix I |
| Date | 8 December 2026 |
| Go-live target | **1 January 2027** (production, daily operation) |
| Classification | Internal: Confidential |

> **How to read this document.** Management: read the **Management Summary** below and Appendix G. Developers: Sections 1–3 explain what we are building and the rules it must follow; Section 4 records what we verified on the two portals; Sections 5–15 are the build specification; Sections 16–22 cover security, operations, deployment, testing, the delivery plan, risks and open decisions; Section 23 is the Phase 2 roadmap; the appendices hold reference material.
>
> Wording used throughout: **MUST** = required for go-live, **SHOULD** = expected unless there is a documented reason, **MAY** = optional.

---

## Management Summary

**What it is.** TenderScout is an internal bot that reads Kenya's two official tender portals, **e-GP Kenya** and **PPIP**, every night. It finds **software development tenders** in the *Consultancy* and *Non-Consultancy Services* categories, and software tenders filed under *Goods*, and works out whether TechBiz Africa qualifies. For each tender it prepares a **draft bid pack** where every point is cited to the tender document, page and clause.

**What the team receives.**

- **One email per tender, as soon as it is analysed**, containing everything about the tender: portal link, all notice details, every document exactly as on the portal (ZIP), the requirements (Mandatory → Technical → Financial → Award) with citations, our gaps, and the draft.
- **A Deadline Board email at the end of every night**, listing all open tenders **with the earliest submission deadline first**, so the team works on the most urgent bids first.
- **A private Telegram bot** for the bot owner, with tender alerts and commands at go-live; one topic per tender and "ask a question about this tender" follow by mid-January.

**RFQs are invitation-only.** Many smaller software jobs come as *Requests for Quotation*. The procuring entity sends these only to suppliers on **its own registered-supplier list**, so they appear on the public portal but cannot be bid for unless we are invited. The bot marks every RFQ as invitation-only, tells us whether we are registered with that body, **visits that body's official website to find how to register as a supplier and whether there is a fee**, and **alerts us whenever a body opens a call for supplier registration**, so we can get onto their lists. Training includes 10 recent software RFQs to find out which bodies to register with.

**A score for every tender.** Because evaluation criteria are published, the bot marks each tender **the way evaluators would**, out of 100 (e.g. *"84/100, pass mark 70"*), and ranks all open tenders by it. If 20 tenders arrive, the team can apply only for the few where we score highest (§11.9).

**A checklist for every tender type.** After training, each method (open tender, EOI, RFP, RFQ, framework, registration call) has its own **true/false checklist**, answered once by the team. Each tender email shows that checklist already ticked, followed by **only what is new, not required, or changed** in this tender (§15.10). Management answers the checklists by **30 Dec**.

**Every tender type is handled differently.** The bot labels each software tender with its procurement method (open tender, EOI → RFP, RFQ, framework, single-source notice…) and tells the team what that method means and **when to act** (§9.7). For example: an EOI is the only way into the later RFP, and a single-source notice can be opened to competition if we respond in time.

**e-GP: permission given to us by phone.** e-GP's Terms of Use (clause 2.4) forbid automatic programs. On 15 December 2026 e-GP told us by phone that **our** bot may read the site if it behaves like a person browsing and runs in a **visible (not headless) Chromium** window. This exception is for our organisation only. The bot reads e-GP automatically from go-live; handing it e-GP tenders by hand stays as the fallback (§3.1.1).

**What it does not do.** It never submits a bid, never logs into e-GP, and never sends anything to a procuring entity. People review every draft and decide.

**Gaps it reports, in three kinds.** *Compliance* (a certificate to obtain or renew), *Buildable* (a feature we can build in time), and *Hard* (e.g. a turnover or experience minimum we can't meet; consider a joint venture).

**Key dates.**

| Date | Milestone |
|---|---|
| 11 Dec 2026 | Blueprint approved; accounts and decisions in §22 |
| 14–15 Dec | **Training Census**: the bot counts every software tender since 1 July 2025 and starts learning them one by one |
| **18 Dec** | **Compliance Catalogue v1** (which certificates we need), **Buyer Map and Registration Plan v1** (which bodies to register with, and the fees), **RFQ Target List** and **Method Checklists v1** **to management** |
| 30 Dec | Compliance Catalogue v2, **Method Checklists v2 answered true/false by the team**, real running-cost estimate |
| **1 Jan 2027, 00:00** | **Go-live: first nightly run** |

**Private data stays private.** The bot stores no certificates, CVs or ID documents, only yes/no status and dates (e.g. *tax compliance: held, valid to 30/06/2027*). Staff appear as anonymous role profiles such as *PM-1*. Nothing private is kept in GitHub.

**What management needs to do now.** Review **Appendix G** and start obtaining missing certificates, especially **ICT Authority accreditation** and **ODPC registration**, which take time. From 18 Dec, use the **RFQ Target List** to apply for supplier registration with the bodies that issue the most software RFQs. Also confirm hosting, name a backup owner for the bot, choose the Claude subscription seat for testing, and ask the legal adviser to confirm the review-window period (§22).

**Releases.** Go-live on 1 Jan delivers the core: which tenders to apply for, what each needs, scores and deadlines. Drafts with screenshots, Telegram topics, the dashboard, RFQ registration features and Q&A follow by mid-January; clarification letters, learning from results and the monthly management report by end of February (§20.1).

**After go-live the bot mostly works from what it learned.** Training stores the requirements, checklists, scoring patterns and buyer knowledge. In production the bot handles routine work **with rules and that stored knowledge**, and calls Claude only for unusual text, unusual scoring tables, drafts for tenders you pursue, and your questions (Claude-light, §5.4.2). If Claude is unavailable, every tender email still goes out as a **partial analysis**.

**Where to register, before go-live.** The **Buyer Map and Registration Plan** (§15.11) lists every body that bought software since July 2025, how it buys, whether you must register with it first, its **registration fees**, and a ranking of where registering pays off. Management gets the top 20 by **18 Dec**.

**Working within subscription limits.** Each Claude task runs in a fresh session with only the text it needs, and progress is saved after every task. When the subscription's usage limit is reached, the bot pauses, says when it will resume, and **continues automatically where it stopped** after the reset (§5.4.1).

**Claude API cost.** Testing runs on the Claude subscription. From go-live, expect at most **USD 25–65 a month** for 30–100 software tenders in full mode, and **roughly 70–90% less in Claude-light mode**, plus about USD 60 one-off for the first night. Recommended: **USD 200 of credit before go-live** and a **USD 150/month** spend limit (§18.4.1).

**How progress is tracked.** The build is split into **76 functional requirements**, each with its own test checklist. An FR is finished only when every item is ticked and its tests pass, then it is committed. Progress is reported as **% of all checklist items done**, overall and per release (Appendix J).

**Technology.** Python, Playwright (Chromium), PostgreSQL, and **Claude** (subscription during testing, organisation API key in production). One server.

---

## Table of Contents

- [Management Summary](#management-summary)
1. [Executive Summary](#1-executive-summary)
2. [Scope, Goals and Non-Goals](#2-scope-goals-and-non-goals)
3. [Guiding Principles and Compliance Rules](#3-guiding-principles-and-compliance-rules)
4. [Source Portal Analysis (verified 8 Dec 2026)](#4-source-portal-analysis-verified-8-dec-2026)
5. [System Architecture](#5-system-architecture)
6. [Component Specifications](#6-component-specifications)
7. [Data Model](#7-data-model)
8. [Pipelines and Scheduling](#8-pipelines-and-scheduling)
9. [Software-Tender Classification](#9-software-tender-classification)
10. [Document Processing and Requirement Extraction](#10-document-processing-and-requirement-extraction)
11. [Eligibility and Fit Engine](#11-eligibility-and-fit-engine)
12. [Organisation Evidence: GitHub Portfolio and Compliance Register](#12-organisation-evidence-github-portfolio-and-compliance-register)
13. [Draft Bid Pack Generation](#13-draft-bid-pack-generation)
14. [Notifications: Telegram, Email and WhatsApp](#14-notifications-telegram-email-and-whatsapp)
15. [Historical Learning: the Tender Knowledge Base](#15-historical-learning-the-tender-knowledge-base)
16. [Security, Privacy and Access Control](#16-security-privacy-and-access-control)
17. [Observability and Operations](#17-observability-and-operations)
18. [Deployment and Infrastructure](#18-deployment-and-infrastructure)
19. [Testing and Acceptance Criteria](#19-testing-and-acceptance-criteria)
20. [Delivery Plan to 1 January 2027](#20-delivery-plan-to-1-january-2027)
21. [Risks and Mitigations](#21-risks-and-mitigations)
22. [Open Decisions](#22-open-decisions)
23. [Phase 2 Roadmap](#23-phase-2-roadmap)
24. [Appendices](#24-appendices)

---

## 1. Executive Summary

TenderScout is an internal bot that, **every day**, reads Kenya's two public procurement portals:

- **e-GP Kenya** — `https://egpkenya.go.ke` (National Treasury electronic Government Procurement system)
- **PPIP** — `https://tenders.go.ke` (Public Procurement Information Portal, run by PPRA)

**Category scope.** Software development work on both portals is advertised mainly under **Consultancy Services** and **Non-Consultancy Services**. The bot reads, learns from and alerts on these two categories, **and on Goods tenders whose wording shows software or is unclear**. Works tenders are ignored (see §9.0 and Risk 12).

**Read once.** Each tender is evaluated **once**. If 100 relevant tenders appear on day 1, all 100 are evaluated and notified on day 1. On day 2 the bot only handles tenders it has never seen, plus tenders that **changed** (addendum, new document, new closing date or cancellation). See §8.4.

From these portals it:

1. **Finds** every newly published software tender in the categories above.
2. **Downloads** all of the tender documents, notices and addenda, and records the **closing date and time**.
3. **Reads** each tender document and pulls out its requirements in the three standard evaluation stages:
   **Mandatory / Preliminary → Technical → Financial**, which together lead to the **Award**.
4. **Compares** those requirements against what TechBiz Africa actually holds:
   - company compliance documents (the *Compliance Register*), and
   - past project evidence: from the organisation's **GitHub** repositories when connected (descriptions, client references, **screenshots** of delivered systems), and from projects added manually in the dashboard.
5. **Decides** whether we qualify (*Eligible*, *Eligible with gaps* or *Not eligible*) and **marks us out of 100 the way the evaluators would**, using the tender's published criteria (§11.9).
6. **Sorts every gap into one of three kinds** (§11.5):
   - **Compliance gap**: a certificate or document we don't hold or that has expired (get it).
   - **Buildable gap**: a functional requirement our existing systems don't cover yet, but which our team **can build** with our stack (the bot estimates effort).
   - **Hard gap**: something we can't fix before closing, e.g. turnover, years in business, or contract-value thresholds (consider a joint venture or skip).
7. **Builds a draft bid pack** (Word document) that maps every requirement to our evidence, places system screenshots **under the specific functional requirement they prove**, and lists all gaps.
8. **Cites its sources.** Every requirement, date, amount and statement in the draft points to the exact tender document, page and clause it came from, e.g. *FR1 User authentication — [TD-2 «RFP_Document.pdf», p. 47, ToR §4.1]*. Anything without a source is highlighted for a human to check. Nothing is invented (§13.5).
9. **Notifies the bid team per tender, as soon as each one is done.** If 10 tenders are found, 10 separate emails go out, each as soon as that tender is finished. Each email holds **everything about the tender**: the portal link, every notice detail, **all documents in a ZIP exactly as they appear on the portal**, the draft, and the requirement list with citations. Reading the email is like reading the tender on the portal (§14.5). The recommended day-one channels are **Telegram + email**, which are plug-and-play. **WhatsApp** is added when Meta approves it (§14.1).
10. **Keeps everything in a private Telegram bot.** The bot is private to its owner. Each tender gets its own topic inside the bot chat, holding the alert, every downloaded document (and original ZIPs), the draft and all updates (§14.6).
11. **Handles RFQs as invitation-only.** Every Request for Quotation is marked 🔒 *invitation-only*, with whether we are registered with that procuring entity (§11.7). Calls for **supplier registration / prequalification** that include ICT or software categories are detected and alerted with high priority (§9.5), and a registration tracker records which bodies we are registered with. For RFQs from bodies we are not registered with, the bot **checks the body's official website** for supplier-registration information, requirements and **fees**, with the page link as source (§9.6).
12. **Closes every night with a Deadline Board email.** After the last per-tender email, one final email lists **all open tenders by submission deadline, earliest first**, so the team works on the bids that close soonest (§14.7).

**GitHub is optional.** The repo is one *source* of past-project evidence, not a requirement. If it is connected, the bot pulls project details and screenshots into the draft. If it is not connected, or a project has no portfolio folder, the bot carries on using the Compliance Register and any manually added projects, and leaves clearly marked placeholders for screenshots (§12.0).

**Runs at midnight.** The main run starts at **00:00 EAT**, when portal traffic is lowest and there is the whole night to analyse each tender (§8.1).

**Training before go-live** (tenders from 1 July 2025 only, when e-GP became mandatory). The bot first **counts every software tender** published since then, of every procurement method, then **learns them one after the other**, recording each: requirements (Mandatory → Technical → Financial → Award), method, and **how the bid was submitted (online on e-GP or physical envelopes)** (§8.3). Its main outputs are the **Compliance Catalogue** (§15.5), the **RFQ Target List** (§15.9) and the **Submission Methods Report** (§8.3.4). A preliminary compliance list based on real tenders is already in **Appendix G**.

**The bot never submits a bid.** A person in the bid team reviews the draft and submits it through e-GP or the procuring entity's own channel.

**Built in Python**, as a set of small services on one server (§5.3).

---

## 2. Scope, Goals and Non-Goals

### 2.1 Goals (MUST, for go-live)

| ID | Goal |
|---|---|
| G1 | Check both portals every night (main run 00:00, with catch-up runs if it fails, §8.1, §8.5) and find every new or updated software tender in the **Consultancy Services**, **Non-Consultancy Services** and **Goods** categories. |
| G2 | Classify each of those tenders as software development or not, with at least 95% recall on the labelled test set. |
| G3 | Download every published document for each software tender, including addenda, and keep versions. |
| G4 | Record closing date/time, opening date/time, pre-bid/clarification deadline, tender security and bid validity. |
| G5 | Extract requirements into Mandatory, Technical and Financial sections with source page references. |
| G6 | Decide eligibility against the Compliance Register and the portfolio (GitHub optional, manual projects always available); explain every decision. |
| G7 | Produce a draft bid pack (.docx) with an evidence matrix, matched past projects and screenshots. |
| G8 | Send a notification with the draft attached on the configured channels (Telegram + email at go-live; WhatsApp when approved), plus Telegram commands. |
| G9 | Send reminders for closing (7 d / 3 d / 24 h) and other key events (clarification deadline, pre-bid meeting, site visit, opening) for tenders marked Pursue or Watch (§14.8). |
| G10 | Ready on 1 Jan 2027: **every software tender since 1 July 2025 learned** (census + one-by-one records) with a **30-tender verified sample** (deep: criteria → opening → award) plus light history (metadata, awards, buyers) for statistics (§8.3). |
| G11 | Keep a complete audit log of every page visited, file downloaded, decision taken and message sent. |
| G12 | **Read-once:** never evaluate or notify the same unchanged tender twice; re-evaluate only on a real change (§8.4). |
| G13 | **Compliance Catalogue:** produce, from all learned tenders (§8.3), the full list of firm-level and individual-level requirements by stage, with frequency. Deliver the first version to management by **18 Dec 2026** (§15.5). |
| G15 | **RFQs and supplier registration:** mark every RFQ as invitation-only with our registration status (§11.7); detect and alert supplier-registration calls (§9.5); deliver the **RFQ Target List** by 18 Dec 2026 (§15.9); keep a registration tracker. |
| G14 | **Gap analysis:** classify every unmet requirement as Compliance, Buildable or Hard gap, with an effort estimate for Buildable gaps (§11.5). |

### 2.2 Non-goals (explicitly out of scope)

- **Submitting bids**, logging into a supplier account to bid, or signing anything on the organisation's behalf.
- Solving CAPTCHAs, bypassing logins, rate limits or other access controls on either portal.
- Hiding the bot's identity by fingerprint spoofing or rotating proxies/IPs.
- Fine-tuning or training a machine-learning model on portal data (see §15. "Learning" here means a structured knowledge base plus retrieval and statistics).
- Tenders from sources other than e-GP and PPIP (entity websites, MyGov newspaper notices). Planned for Phase 2 (§23).
- Tenders in the **Works** category, and **Goods** tenders that are clearly not software. Goods tenders for a software system are in scope (§9.0). The config switch `include_goods_category` is **on** by default; turning it off drops all Goods tenders again.
- Pricing decisions. The bot gives price *intelligence* (historical award values); people set the price.

### 2.3 Users and roles

| Role | Who | What they do in the system |
|---|---|---|
| Bot Owner | The person who owns the Telegram bot (private to them alone) | Only Telegram user: full archive, commands, decisions, Q&A, system alerts |
| Bid Manager | Head of bids / business development | Gets all per-tender emails and the Deadline Board, decides Pursue / Skip, approves drafts |
| Bid Contributor | Technical lead, finance, admin | Receives per-tender emails, fills in gaps, attaches the real documents at submission |
| Compliance Officer | Admin / company secretary | Keeps the Compliance Register current: true/false status and valid-until dates (§12.3) |
| System Admin | Engineering | Runs and monitors the system, manages keys and configuration; receives system alerts by email |
| Viewer | Management | Read-only dashboards and weekly digest |

---

## 3. Guiding Principles and Compliance Rules

These rules are part of the specification. Code review MUST check for them.

### 3.1 Responsible access to government portals

The organisation wants the bot to "behave like a real user", so it uses a **real Chromium browser (Playwright)**. That is needed anyway: e-GP is a JavaScript single-page application whose download links have no plain URLs (§4.2). "Behave like a real user" means **browse at a human pace using normal browser features**. It does **not** mean disguising automation.

| Rule | Requirement |
|---|---|
| R1 Rate | At most **1 page navigation every 3–8 seconds** (randomised) per portal, **one browser context per portal**, no parallel crawling of the same portal. |
| R2 Hours | The main daily run starts at **00:00 EAT** (§8.1). Training crawls and the light-history load also run only at night (00:00–06:00 EAT). |
| R3 Public data only | Only pages and documents available **without logging in**. No supplier credentials are stored in the bot. |
| R4 No evasion | No CAPTCHA solving, no stealth plugins, no proxy rotation. If a CAPTCHA, block (HTTP 403/429) or login wall appears, the bot **stops that portal for the run and alerts the owner** (Telegram) and the System Admin (email). |
| R5 Identification | Use the stock Playwright Chromium user agent with a contact suffix if the team agrees, e.g. `... TenderScout/1.0 (+mailto:bids@<org-domain>)`. |
| R6 Terms | Before go-live, the System Admin MUST read and file the current *Terms & Conditions* of both portals (linked in their footers) and `robots.txt`. Any clause restricting automated access MUST be escalated to management/legal before production use. |
| R7 Back-off | Exponential back-off on errors (30 s → 2 min → 10 min), maximum 3 retries per page, and a circuit breaker after 10 consecutive errors. |
| R8 Caching | Never download the same file twice. Use document IDs and content hashes (§7). |

#### 3.1.1 Portal terms as filed (15 December 2026)

Both portals were read on 15 December 2026. The copies, with SHA-256 sums, are in `docs/portal-terms/2026-12-15/`.

| Portal | What was found | Decision |
|---|---|---|
| **e-GP** (`egpkenya.go.ke`) | *General Terms of Use* (PDF dated 22 Nov 2024), privacy statement (Nov 2024), cookies policy, disclaimer. No `robots.txt`. **Clause 2.4:** no "deep-link, page scrappers, robotics, web spiders or other automatic device, program, algorithm or methodology, or any similar or equivalent manual process" to access, copy or monitor the system. Clause 2.2 allows viewing, printing and downloading, with the Treasury named as source. Clause 4.2: terms may change without notice. | **Automated reading allowed for our organisation only**, under the exception e-GP gave by phone on 15 December 2026 (below). |
| **PPIP** (`tenders.go.ke`) | `robots.txt` allows all paths. Yearly OCDS datasets offered for download. The footer's *Privacy Policy* and *Disclaimer* links lead nowhere; no terms of use or data licence found. | **Automated reading allowed** under R1–R8. **PPRA confirmed on 15 December 2026 that it has no objection to the bot** ([name, role]); written confirmation requested. |

**Running the bot in Chromium does not change this.** The bot drives Chromium through Playwright on the organisation's behalf. That is still an "automatic program" under clause 2.4, however human its pace, and R4 forbids making it look like a person. The request to the Treasury therefore describes the bot exactly as it is (§3.1 R1–R5) and asks for permission.

**Fallback when the e-GP adapter is off (e-GP manual intake):**

1. Each working day a named person opens e-GP in their own browser, searches with the Appendix C keywords, and downloads the notice and documents of every possible software tender (clause 2.2 allows this).
2. They give the files and the tender reference to the bot (Telegram command or an upload folder). The bot records the portal as `egp`, the source as `manual`, and who supplied it.
3. From there everything is the same as for PPIP: reading, requirements, score, email, Deadline Board.
4. Management and legal also confirm that this daily search by a person is acceptable, because clause 2.4 also mentions an "equivalent manual process".

**Exception granted by e-GP (15 December 2026, by phone).** During a call with e-GP the owner was told that our bot may read e-GP on these conditions:

- it **behaves like a person** browsing the site: it opens the pages a person would open, clicks the links, scrolls, and works at a person's pace (R1);
- it runs **Chromium in a visible window, never headless**;
- it uses e-GP **like a normal guest user**: the stock Chromium browser, with no extra identification in the user agent (e-GP said none is needed, so R5's contact suffix is not used on e-GP);
- the exception is **given to our organisation only, because we asked**. It is not general permission, cannot be passed on (clause 9.2), and is not to be relied on by anyone else.

Who gave it: [name, role, e-GP office]; date and time: 15 December 2026, [time]. **Evidence: e-GP recorded the call and treats the recording as its record of acceptance for our organisation; e-GP said no letter is needed.** Call reference (if e-GP gave one): [reference]. Our own note of the call is filed as `docs/portal-terms/2026-12-15/egp-call-note.md`.

What this changes:

- **The e-GP adapter (FR-011, FR-012) is built as designed**, with `HEADLESS=false` for e-GP and the conditions above as tests.
- **It is on by default** (`EGP_ENABLED=true`), by the owner's decision: permission has been given. The setting is the off switch. Manual intake stays as the fallback if the adapter is ever stopped.
- "Behaves like a person" is about **how** the bot uses the site. It does not mean hiding who it is: R3, R4 and R5 still apply (no login, no CAPTCHA solving, no stealth plugins or proxies; it stops on any block).
- The server has no screen, so a virtual display (Xvfb) shows the window: a real, visible Chromium window, not headless mode.
- If e-GP withdraws or changes the exception, the adapter stops the same day.

**Effect on the build (before the phone call; kept as the fallback).** Manual intake is built as a small FR of its own so that it stays available. The FR register and Appendix J.6 change after build stage 1 finishes, so that the stage 1 work is not disturbed. If permission is given, the adapter is built as first designed (§4.2, §6.2), still following R1–R8.

**Recheck.** e-GP's terms may change without notice: the System Admin rereads both portals' terms on the first working day of each month and files any new version.

### 3.2 Data protection (Kenya Data Protection Act, 2019)

- Opening reports and contract lists include **supplier names and partly masked emails/addresses** (verified §4.2.5). The bot stores **business-level data only** (company name, bid price, outcome). It MUST NOT collect or try to unmask personal emails, phone numbers or ID numbers.
- Competitor data is used only for internal market analysis and is never published.
- The bot stores **no** staff CVs, IDs or certificates. Key staff appear only as pseudonymous role profiles (e.g. PM-1), and the Compliance Register holds only yes/no status and dates. Both are **encrypted at rest**, and access is limited by role (§12.3, §16).

### 3.3 Human-in-the-loop

- Eligibility is a **recommendation**, never a final decision. Every alert (Telegram, email, WhatsApp) says the bid pack is a **draft for review**.
- Anything the bot is unsure about (confidence below threshold) is labelled **"Needs human check"** rather than guessed.

### 3.4 Engineering style

- Prefer reading the JSON the portal's own front end loads (captured through the browser's network layer) over scraping HTML text; fall back to the DOM only if needed.
- Small, testable modules. Each portal adapter can be replaced without touching the rest.
- Every extracted value keeps a **provenance link**: source URL, document ID, page number and text snippet.

---

## 4. Source Portal Analysis (verified 8 Dec 2026)

> The findings below were observed directly in a browser on **8 December 2026**. The API paths are **internal, undocumented endpoints** used by each portal's own front end. They can change without notice. The adapters MUST treat them as unstable: validate the response shape, alert on changes, and fall back to DOM extraction.

### 4.1 PPIP — `https://tenders.go.ke`

**Technology:** Laravel back end with a Vue/Vuetify single-page front end. Data is loaded as JSON from `/api/...`.

**Scale shown on the home page (8 Dec 2026):** 291,978 tenders published; 149,598 contracts signed. Active tenders list: 459 entries.

**Site sections:** Home, Tenders, Contracts, PE-to-PE Contracts, Notices, **OCDS**, Procuring Entities, Suppliers. Quick filters for Works, Goods, AGPO, Consultancy Services and Non-Consultancy Services.

#### 4.1.1 Endpoints observed

| Purpose | Method & path | Notes |
|---|---|---|
| Active tenders (paged) | `GET /api/active-tenders?perpage=10&page=1&sortby=&order=asc&tender_ref=&title=&pe:name=&procurementMethod:title=&close_at=&published_at=&addendum_added=` | Paged JSON (`current_page`, `data[]`, `total`). The `title` filter works (e.g. `title=system` returned 9 active results). |
| Published contracts (awards) | `GET /api/get/all/published-contracts?perpage=10` | Award date, start/end, contract number, amount, PE, supplier, method, category, `tender_id`. |
| Contract explorer | `GET /api/explore-contracts` | Summary data. |
| OCDS dataset index | `GET /api/ocds/index?perpage=10&page=1` | One dataset per financial year, **2018/2019 → 2026/2027**. Each has `src` like `public/OCDS/2026-2027.json`. |
| Financial years | `GET /api/all/financialyears` | Lookup. |
| AGPO groups | `GET /api/agpogroup/all` | Lookup. |
| Tender documents | `GET /storage/Documents/<timestamp>-<slug>.pdf` | Relative URL taken from `documents[].url`. |
| Excel export | "Download Excel" button on lists | Useful fallback. |

#### 4.1.2 Tender object (fields returned)

`id, ocid, pe_id, status_id, procurement_method_id, procurement_category_id, financial_year_id, title, tender_ref, venue, published_at, close_at, opening_date, tender_fee, bid_security_percent, bid_security_value, passmark, terminated, addendum_added, selection_method_id, is_agpo, description, evaluation_start_date, evaluation_end_date, is_reservation, validity_in_days, agpo_group_id, pe{}, procurement_method{}, procurement_category{}, financial_year{}, submission_methods[], bidder_categories[], contracts[], documents[], bidders[], addenda[], agpo_groups[] ...`

- `ocid` follows the Open Contracting format (for example `ocds-5whusi-315151-<tender_ref>`). It is the **join key** between tenders, OCDS records and contracts.
- `documents[]` items include `description`, `url`, `type.description` (e.g. "Tender Document", "Tender Notice") and `type.category.code` (e.g. `tenderDetails`).
- `close_at` is a local timestamp (`YYYY-MM-DD HH:MM:SS`, Africa/Nairobi).

**Example of software tenders seen on 8 Dec 2026** (with `title=system`): an ERP Expression of Interest from Central Bank of Kenya (closing 11 Dec 2026), an upgrade of the Integrated Political Parties Management System for ORPP (17 Dec 2026), and an RFP from ICT Authority to enhance the Smart Academy Portal (22 Dec 2026). These are exactly the kind of tenders the bot targets.

**Observation:** most active PPIP tenders on the day came from **county governments, NG-CDF offices and hospitals**. National-level entities have largely moved to e-GP, so **both portals are needed** for full coverage.

### 4.2 e-GP Kenya — `https://egpkenya.go.ke`

> **Access:** allowed for our organisation under e-GP's exception of 15 December 2026, on its conditions (§3.1.1). This section describes the site as observed on 8 December 2026.

**Technology:** Angular single-page application (lazy-loaded JS chunks). Data is loaded from `/api/...`. Action links such as *View Tender Notice* and *Download Document* are `javascript:void(0)` handlers, so **a real browser is required**.

**Background:** e-GP supplier registration became mandatory for participating in government procurement from **1 July 2025**. Bidding on e-GP needs a registered supplier account. The bot does not use one (R3).

**Public menu:** Procurement Plans, Disposal Plans, **Tenders**, **Contracts**, e-Auctions, Registered Procuring Entities, Registered Suppliers, e-Catalogue.

#### 4.2.1 Tender list tabs and counts (8 Dec 2026)

| Tab | Count | Use |
|---|---|---|
| Active | 843 | Daily discovery |
| Closed | 19,023 | Training pool and light history (§8.3) |
| Terminated | 497 | Mark tenders as cancelled |
| Opened Bid(s) | 16,168 | Opening reports: bidders and bid prices |

Each list row shows: Tender ID (numeric, e.g. `40448`), Tender Reference No., Procuring Entity, Procurement Category, Procurement Method, Tender Start and End Date & Time (format `DD/MM/YYYY HH:MM:SS`), *View Tender Notice*, sometimes *Download Document*, and in the opened tab *View Tender Opening Report*. Lists are paged (10 per page, "Go to page" control).

**RFQ visibility (observed 8 Dec 2026).** An RFQ for consultancy services to finalise interactive mobile applications (Agriculture and Food Authority, Tender ID 37920, `AFA/732/RFQ/0078/2026-27`) was listed on the public Active tab but did **not** appear in a registered supplier's logged-in account. This matches section 106 of the Public Procurement and Asset Disposal Act: the request for quotations is given to persons **registered by the procuring entity** (at least three). Public listing ≠ able to bid. See §11.7.

#### 4.2.2 Endpoints observed

| Purpose | Method & path |
|---|---|
| List data for tabs | `POST /api/xcommon/get-ten-tab-tender-details` |
| Procurement-type lookup | `GET /api/xcommon/get-master-procurementtype` |
| Tender detail | `POST /api/tender/get-tender-details/0/{tenderId}/1/0` |
| Bid currency lookup | `GET /api/tender/get-bid-currency` |
| Opening report | `GET /api/tender/view-tender-opening-report-details/{tenderId}/0` |
| Tender summary | `GET /api/tender/get-tender-summary/{tenderId}` |

Page routes (they contain a server-generated hash token, so they **must be reached by clicking**, not built by hand):

- `/tender/before-view-tender-notice/{tenderId}/{n}/{hash}?flag=5`
- `/tender/before-tender-opening-report/{tenderId}/0/{hash}?flag=1`
- `/contract` — contracts list

#### 4.2.3 Tender notice fields (seen on the notice page)

Tender Title, Procuring Entity, PE physical address, Procurement Category, Procurement Method, Source of Fund, Opening Level (single/two-envelope), Is Reservation Applicable, Pre-Bid Meeting, Site Visit, Bid Validity Period (days), Bidding Type (national/international), **Technical Evaluation Process** (e.g. "Yes/No basis" or scored), Preference, Joint Venture allowed, Sub-contracting, Bid Evaluation (item-wise/lot-wise), Tender Security, Performance Security, and the **Key Dates**: advertisement, pre-bid clarification end, submission start, **submission end (closing)**, opening.

#### 4.2.4 Contracts list fields

Procuring Entity, Supplier, Contract Number, Contract Title, Category, Method, Effective/Start/End dates, Contract Amount, Status, *View More*.

#### 4.2.5 Opening report fields

Tender ID/ref, PE, method, submission end, title, opening date/time, envelope names (e.g. "Non-Financial Forms, Financial"), **total bids received**, and a supplier table with name, address, masked email, forms submitted, number of supporting documents, final submission time and *View Bid Price*. Also tender security details and committee remarks.

### 4.3 What each portal gives across the tender lifecycle

| Stage | PPIP | e-GP |
|---|---|---|
| Notice and closing date | Yes (JSON) | Yes (list + notice page) |
| Tender document (contains Mandatory / Technical / Financial criteria) | Yes (`/storage/Documents/...`) | Yes (*Download Document*, browser download) |
| Addenda | Yes (`addenda[]`, `addendum_added`) | Yes (on notice; check on each run) |
| Opening (who bid, at what price) | Limited (`bidders[]` if published) | **Yes** (opening report) |
| Evaluation report | Usually **not public** | Usually **not public** |
| Award / contract | **Yes** (contracts, OCDS) | **Yes** (contracts list) |
| Bulk history | **OCDS yearly JSON** (2018/19 →; TenderScout loads from 1 Jul 2025 only, §8.3.0) | Closed + Opened tabs (crawl) |

**Important limitation:** full evaluation reports (why a bidder failed mandatory or technical stages) are generally not published. The bot learns **criteria** from tender documents and **outcomes** from opening reports and awards. It does not see the procuring entity's internal scoring. Results of our *own* bids, recorded by the bid team (§15.4), fill this gap.

---

## 5. System Architecture

### 5.1 Context diagram

```mermaid
flowchart LR
    subgraph Portals[Public procurement portals]
        EGP[e-GP Kenya<br/>egpkenya.go.ke]
        PPIP[PPIP<br/>tenders.go.ke]
    end

    subgraph TS[TenderScout platform]
        SCH[Scheduler]
        CRAWL[Crawler workers<br/>Playwright Chromium]
        STORE[(PostgreSQL + pgvector)]
        OBJ[(Object storage<br/>documents, screenshots)]
        DOC[Document processor<br/>parse, OCR, chunk]
        EXT[Requirement extractor<br/>LLM + rules]
        ELIG[Eligibility & fit engine]
        PORT[Portfolio indexer]
        GEN[Bid-pack generator .docx]
        NOTIF[Notification service]
        ADMIN[Admin API + dashboard]
    end

    GH[GitHub organisation<br/>OPTIONAL, read-only GitHub App]
    MAN[Manual portfolio<br/>dashboard uploads]
    VAULT[Compliance Register<br/>yes/no status, no documents]
    LLM[Claude<br/>subscription in testing,<br/>API key in production]
    WA[WhatsApp Cloud API<br/>when approved]
    EM[Email SMTP]
    TG[Telegram Bot API]
    USERS[Bid team<br/>email]
    OWNER[Bot owner<br/>private Telegram]

    SCH --> CRAWL
    CRAWL --> EGP
    CRAWL --> PPIP
    CRAWL --> STORE
    CRAWL --> OBJ
    OBJ --> DOC --> EXT --> STORE
    EXT <--> LLM
    GH -.optional.-> PORT --> STORE
    MAN --> PORT
    PORT --> OBJ
    VAULT --> STORE
    STORE --> ELIG --> GEN --> OBJ
    GEN --> NOTIF
    NOTIF --> WA --> USERS
    NOTIF --> TG --> OWNER
    NOTIF --> EM --> USERS
    OWNER -.commands, Q&A.-> TG
    ADMIN --> STORE
```

### 5.2 Daily processing sequence

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant C as Crawler
    participant P as Portal
    participant D as Doc Processor
    participant X as Extractor
    participant E as Eligibility
    participant G as Generator
    participant N as Notifier

    S->>C: start run (portal, mode=daily)
    C->>P: open list (Active), page through
    P-->>C: list JSON (captured from network)
    C->>C: upsert tenders, find new/changed
    C->>C: classify software vs not
    loop each software tender (new or changed)
        C->>P: open notice, capture detail JSON
        C->>P: download documents and addenda
        C-->>D: document IDs
    end
    D->>D: text extraction / OCR, chunking, embeddings
    D-->>X: chunks
    X->>X: extract Mandatory / Technical / Financial
    X-->>E: requirement set
    E->>E: match Compliance Register + portfolio, score
    E-->>G: decision + evidence
    G->>G: build draft bid pack (.docx)
    G-->>N: package ready
    N->>N: per-tender email + Telegram topic (+ WhatsApp when approved)
    N->>N: after the last tender: Deadline Board email
```

### 5.3 Technology stack

| Layer | Choice | Why |
|---|---|---|
| Language | **Python 3.14: decided** (the version the Django kit is tested on). Every component (crawler, workers, API, dashboard, bots) is Python | Strongest built-in ecosystem for browser automation, PDF/OCR, Office files, data and AI work |
| Browser automation | **Playwright for Python**, bundled **Chromium** | Real browser, network-response capture, download handling |
| Job queue | **Celery + Redis** (or Dramatiq) | Retries, rate limits, separate queues per stage |
| Scheduler | **Celery Beat** (cron schedules, Africa/Nairobi) | |
| Database | **PostgreSQL 16 + pgvector** | Relational data plus semantic search in one place |
| Object storage | **S3-compatible** (MinIO self-hosted, or AWS S3 / Cloudflare R2) | Documents, screenshots, generated packs |
| PDF/Office parsing | PyMuPDF, pdfplumber, python-docx, openpyxl, LibreOffice (headless, for .doc/.xls conversion) | |
| OCR | Tesseract 5 (eng), with `ocrmypdf` | Scanned tender documents are common |
| LLM | **Claude** (Anthropic). **Testing:** Claude subscription via the Claude Code CLI in headless mode (the one non-Python tool, installed in the LLM worker image). **Production:** Anthropic Python SDK with an API key. Switched by one setting (§5.4) | Long context for 100+ page tender documents |
| Embeddings | Local open-source model (e.g. `BAAI/bge-m3`, 1024 dimensions) run on the VM with `sentence-transformers`; stored in pgvector | Claude has no embeddings endpoint; a local model costs nothing per call and keeps working in subscription mode |
| Document generation | `docxtpl` (Jinja templates in Word) + python-docx; optional PDF via LibreOffice | Editable drafts |
| Telegram | `python-telegram-bot` (a release that supports Bot API 9.4+ topics in private chats), webhook mode | |
| Email | `aiosmtplib` + Python `email` package; `icalendar` for `.ics` files | Per-tender emails, Deadline Board, calendar files |
| Spreadsheets / ZIP | `openpyxl`; Python `zipfile` | Requirements sheets, Deadline Board, portal ZIPs |
| Web framework | **Django 6.1**, from the K09 project kit (`mcda-kit-backend-django`) | Tested skeleton, settings, security headers, logging and CI; login and admin screens built in |
| Data access / validation | Django models and migrations; Pydantic v2 | Models, migrations, JSON-schema validation of Claude output |
| Quality | `ruff`, `mypy`, `pytest` | |
| WhatsApp | **WhatsApp Business Platform — Cloud API** (Meta Graph API) | Official, supports document messages |
| GitHub | **GitHub App**, read-only, via REST/GraphQL (`githubkit` or `PyGithub`) | Fine-grained, revocable access |
| Admin API | Django REST Framework | |
| Admin UI | Django admin, plus Django templates + HTMX where the admin is not enough | Keeps the whole system in one language |
| Observability | Sentry, Prometheus + Grafana, structured JSON logs (Loki) | |
| Packaging | Docker + Docker Compose (single VM for go-live) | |

### 5.4 LLM provider: Claude, subscription during testing, API key in production

All AI work (classification, extraction, matching, drafting, clarification letters, tender Q&A) goes through **one internal interface**, so the way Claude is reached can change without touching the rest of the code:

```python
class LLMClient(Protocol):
    def complete_json(self, task: str, system: str, user: str,
                      schema: type[BaseModel], model: str) -> BaseModel: ...
    def complete_text(self, task: str, system: str, user: str, model: str) -> str: ...
```

Two implementations, chosen by `LLM_AUTH_MODE`:

| | **Testing: `subscription`** | **Production: `api_key`** |
|---|---|---|
| How Claude is called | Claude Code CLI in headless mode: `claude -p --output-format json --model <model>`, started as a subprocess by the worker | Anthropic Python SDK (`anthropic`), Messages API |
| Authentication | `CLAUDE_CODE_OAUTH_TOKEN`, a long-lived (about one year) token created once with `claude setup-token`, backed by a Claude Pro, Max, Team or Enterprise plan | `ANTHROPIC_API_KEY` from the Claude Console, organisation account |
| Billing | Included in the subscription, **subject to the plan's usage limits** | Pay per token, controlled by `LLM_DAILY_BUDGET_USD` |
| Structured output | Prompt asks for JSON only. The worker parses and validates with Pydantic and retries once on invalid JSON | Tool use / structured output with the JSON schema |
| Training (all software tenders since 1 Jul 2025, §8.3) | Processed one by one in batches; pauses at usage limits and resumes; may take several days | **Message Batches API** if the count is large (§8.3.2) |
| Prompt caching | Not controlled by us | Enabled for long tender documents that are re-used across passes |

**Models (configurable per task):** `claude-haiku-5-5` for classification, `claude-sonnet-5-5` for extraction, matching and Q&A, and `claude-opus-5-5` for drafting the technical approach and clarification letters.

**Rules for subscription mode**

- **Internal testing only.** The subscription token belongs to the person or seat that created it. Anthropic's Agent SDK documentation says third-party developers may not offer claude.ai login or subscription rate limits in products they build, and should use API keys instead. TenderScout is an internal tool, but for anything beyond testing, use `api_key` mode under the organisation's account. That also removes the dependency on one person's subscription (§16.1).
- **No tools for Claude in the bot.** The CLI subprocess runs with built-in tools disabled (no file, shell or web access). It gets text in and returns JSON out, in an empty temporary working directory. Tender documents are untrusted input (§16), so Claude must not be able to act on instructions hidden in them.
- **Usage-limit handling.** Every task runs in a fresh session and is checkpointed; at a usage limit the bot pauses, tells the owner when it expects to resume, and **continues automatically where it stopped** after the reset (§5.4.1). Per-tender emails still go out for tenders that finished.
- **Data settings.** Only public tender text and **metadata** about our evidence are sent to Claude, never documents: the bot does not store any (§12.3). On a consumer plan (Pro/Max), switch off the setting that allows chats to be used for model training. A Team or Enterprise seat is preferred for testing.
- **Token storage.** `CLAUDE_CODE_OAUTH_TOKEN` is a secret like any API key (§16). It is revoked when testing ends.

#### 5.4.1 One fresh session per task, and automatic resume after usage limits

The Claude subscription has **usage limits that reset after a time window** (a rolling session window of about 5 hours, and on some plans a weekly limit). Two design rules protect the subscription and keep the bot working through these limits.

**Rule 1: every Claude task runs in a new, clean session.**

- The work is split into **small tasks**. One task is one call with one purpose, e.g. *"classify tender 40448"*, *"extract mandatory requirements from TD-2, Section III"*, *"score tender 40448"*, *"draft methodology for tender 40448"*.
- Each task starts a **fresh session**:
  - in subscription mode, a new `claude -p` process, never `--continue` or `--resume`, in a new empty temporary directory that is deleted afterwards, with built-in tools disabled;
  - in API mode, a single stateless request.
- **No conversation history** is carried from one task to the next. Each task receives **only what it needs**: the task instruction, the relevant document chunks (§10.2), and the small facts required (e.g. checklist answers). This keeps every context window small, and tokens per task low.
- Large documents are **split by section** into several tasks rather than sent whole. A task whose input would exceed `LLM_MAX_INPUT_TOKENS` (default 60,000) is split automatically, never silently cut short.
- Anything a later task needs (extracted requirements, scores, citations) is read from the **database**, not from an earlier conversation.

**Rule 2: progress is saved after every task, so the bot always continues where it stopped.**

- Every task is a row in the `llm_task` table (below) **before** it runs. Its result is saved **before the next task starts**. A task is never repeated once DONE; its input is fingerprinted, so a re-run with identical input re-uses the saved result.
- **When a usage limit is reached:**
  1. The current task is marked `WAITING_LIMIT`. Nothing is lost; its input is still stored.
  2. All Claude queues pause. Crawling and downloads (which don't use Claude) continue.
  3. The bot reads the **reset time** from the CLI's error message. If none is given, it checks again every 30 minutes (`LLM_LIMIT_RETRY_MINUTES`).
  4. The owner gets a Telegram message: *"Claude usage limit reached at 02:14. 23 tasks waiting. Expected to resume about 06:40."*
  5. **After the reset, work resumes automatically**, starting with the task that was interrupted and then the rest in **priority order**. No one needs to restart anything. The owner gets *"Resumed at 06:41: 23 tasks remaining."*
- **Priority order after a pause** (and whenever capacity is short):
  1. tenders closing soonest (nightly run);
  2. updates/addenda to tenders already notified;
  3. owner questions (`/ask`);
  4. website checks and registration calls;
  5. training (uses whatever capacity is left).
- **Pacing to avoid hitting limits:** the worker spaces Claude tasks (`LLM_MIN_SECONDS_BETWEEN_TASKS`) and can cap tasks per window (`LLM_MAX_TASKS_PER_WINDOW`, measured during the pilot), so the nightly run isn't starved by training.
- **Crashes and restarts:** the same rule applies. On start-up the worker picks up every task not DONE, in priority order.
- **Weekly limit reached:** the pause may last days. The owner is alerted with the expected reset and the option to switch to the API key (§5.4). Emails for tenders already finished keep going out; the Deadline Board marks tenders still waiting as *"analysis paused: usage limit"*.
- **Notifications are never duplicated:** emails and Telegram posts are sent by their own idempotent jobs (§14.4), only after a tender's tasks are all DONE.

```sql
CREATE TABLE llm_task (
  id bigserial PRIMARY KEY,
  tender_id bigint REFERENCES tender(id),
  kind text,              -- CLASSIFY, EXTRACT, MISSED_ITEMS, METHOD, SUBMISSION, MATCH, SCORE, DRAFT, LETTER, QA, WEBSITE, CATALOGUE...
  priority int,           -- lower = earlier (see priority order)
  input_ref jsonb,        -- chunk ids, document ids, parameters: no full text duplicated
  input_hash char(64),    -- same input → re-use result
  model text,
  status text CHECK (status IN ('PENDING','RUNNING','DONE','FAILED','WAITING_LIMIT')),
  attempts int DEFAULT 0,
  resume_after timestamptz,          -- set from the usage-limit reset time
  output jsonb, tokens_in int, tokens_out int, cost_usd numeric(10,4),
  error text, created_at timestamptz DEFAULT now(), finished_at timestamptz
);
CREATE INDEX ON llm_task (status, priority, resume_after);
```

The same mechanism is used in API mode for rate limits and budget stops. Only the reason and the resume time differ.

#### 5.4.2 After go-live: knowledge first, Claude only where needed (Claude-light)

**What training gives the bot.** Claude does not remember anything between tasks, and no model is retrained. Training fills the **database** with knowledge the bot can use on its own:

- the **Compliance Catalogue** with every wording variant seen for each requirement;
- the **Method Checklists**;
- the **Scoring Guide** with common scoring-table layouts;
- the labelled census, used to train a **small local classifier**;
- the **Submission Methods Report**;
- the **Buyer Map** (§15.11).

**Production modes** (`LLM_PRODUCTION_MODE`):

| Mode | What runs without Claude | When Claude is called | Use |
|---|---|---|---|
| **`light`** (default after training) | Software classification (local classifier + keywords); method, dates, entity, category, fees (portal fields); requirement matching against the **pattern library** (page found by text search, citation kept); checklist ticks; mandatory gate; objective score items; common scoring-table layouts (rule parser); How-to-submit from standard notice fields; emails, board, reminders, Telegram | Only for: **paragraphs not matched** by any pattern (sent as small tasks); **unusual scoring tables**; free-text submission instructions; **drafts for PURSUE tenders**; letters; `/ask` | Normal production |
| `full` | — | All analysis steps as in §10–§13 | Training, pilot, and re-checking a tender on request (`/fullcheck <id>`) |
| `off` | Everything in `light` | Never | Usage-limit pause, budget stop, or Claude unavailable |

**Partial analysis (no Claude).** In `off` mode, or while waiting for a usage-limit reset, every tender email is **still sent**: documents, notice details, method, dates, how to submit, the matched checklist and objective score. It is marked **"Partial analysis"** with a list of what was **not** checked (e.g. *"4 paragraphs on pages 12–15 not matched; scoring table not read"*). When Claude is available again, the unchecked parts are analysed and an **UPDATED** email follows.

**The pattern library grows.** Every time Claude (or a person, through the corrections loop §15.7) confirms what an unmatched paragraph means, the new wording is added to the pattern library. Over time more tenders are handled entirely without Claude.

```sql
CREATE TABLE requirement_pattern (
  id bigserial PRIMARY KEY,
  item_key text REFERENCES compliance_item(key),   -- or a catalogue item key
  stage text, method text,                          -- optional: method-specific wording
  pattern text,                                     -- normalised phrase or regular expression
  threshold_extractor text,                         -- e.g. how to read "within 6 months"
  source text CHECK (source IN ('TRAINING','CLAUDE_CONFIRMED','CORRECTION')),
  times_matched int DEFAULT 0, created_at timestamptz DEFAULT now()
);
```

**Expected effect:** in light mode, Claude use per tender is expected to fall by roughly **70–90%** compared with full mode. That keeps the subscription comfortably within limits and cuts API cost by a similar share (§18.4.1). **Quality guard:** light mode must keep mandatory-requirement recall at **≥ 90%** on the evaluation set (A43). If it drops, the affected tender types switch back to `full` until the patterns are improved.

**Switch to production (January, after the pilot has measured usage):**

1. Create an organisation account in the Claude Console, set a spend limit, and create `ANTHROPIC_API_KEY`.
2. Set `LLM_AUTH_MODE=api_key`. No code change.
3. Run the extraction evaluation set (§19.1) in both modes and compare results. They should match within tolerance.
4. Revoke the subscription token.

> **Recommendation:** start training on the subscription. It processes tenders one by one and resumes after usage limits. Watch the daily progress message: if the census is large (roughly 150+ tenders) or training will not finish by 28 Dec, switch to the API key with the Batch API (§8.3.2). The go-live night (about 100 open tenders, §8.1) is the other pressure point: tenders **closing soonest go first**, and each email goes out as soon as it is done. Plan the API key for **regular production use in January**.

---

## 6. Component Specifications

### 6.1 Scheduler

- Runs cron schedules in **Africa/Nairobi** (§8.1).
- Creates a `crawl_run` record per portal per run, and never starts a run for a portal that already has one in progress (distributed lock in Redis with a TTL).
- Starts the downstream stages for whatever is new when a crawl finishes.

### 6.2 Crawler service (portal adapters)

A common interface, with one adapter per portal:

```python
class PortalAdapter(Protocol):
    portal: Literal["EGP", "PPIP"]

    async def list_tenders(self, tab: str, since: datetime | None) -> AsyncIterator[TenderStub]: ...
    async def fetch_detail(self, stub: TenderStub) -> TenderDetail: ...
    async def fetch_documents(self, detail: TenderDetail) -> list[DownloadedDoc]: ...
    async def fetch_opening_report(self, tender_ref: PortalRef) -> OpeningReport | None: ...
    async def list_contracts(self, since: date | None) -> AsyncIterator[ContractRecord]: ...
```

#### 6.2.1 Browser behaviour (both adapters)

- One `BrowserContext` per portal per run, with `accept_downloads=True`, locale `en-KE`, timezone `Africa/Nairobi` and viewport 1366×768.
- **Headless** in production. **Headed** mode available through `HEADLESS=false` for debugging.
- **Network capture pattern:** register `page.on("response")` for `/api/` URLs, keep the JSON bodies, and use them as the main data source. The DOM is only a fallback.
- Human pacing: random wait of 3–8 s between navigations, scroll the list into view before clicking, and wait for `networkidle` before reading.
- Downloads: `async with page.expect_download() as dl: await link.click()`, then `dl.value.save_as(tmp)`, then hash and upload to object storage.
- On each run, save a **HAR file** and a **screenshot of the first page of each list** for audit and debugging (kept 14 days).
- Detect stop conditions (R4): HTTP 403/429, a CAPTCHA widget, a login redirect, or a sudden change in response shape. Then close the context, mark the run `HALTED`, and alert the owner on Telegram (catch-up rules in §8.5).

#### 6.2.2 PPIP adapter

1. Open `https://tenders.go.ke/tenders` in the browser (this sets cookies and loads the app).
2. Daily mode: call `/api/active-tenders` **from inside the page context** (`page.evaluate(fetch(...))`, same origin) with `perpage=50`. Go through every page until done. Sort by `published_at` and stop early once a full page is older than the last successful run minus 2 days (overlap safety).
3. **Category gate:** keep tenders whose `procurement_category.title` is `Consultancy Services` or `Non Consultancy Services` (match the IDs from the lookup, not the text), and Goods tenders that look like software or are unclear (§9.0). Drop all others before any further work, and log each drop. For every kept tender, upsert using `ocid` as the natural key, and compare a hash of the key fields (`title, close_at, addendum_added, documents[].id, terminated`) to detect changes.
4. For software tenders (§9), download each `documents[].url` (prefix `https://tenders.go.ke`). Skip anything whose `portal_doc_id` already exists.
5. Contracts: daily pull of `/api/get/all/published-contracts` sorted newest first, until records older than the last run.
6. Light history: download the yearly OCDS files listed by `/api/ocds/index` **once each** (§8.3, Part B), rather than crawling 290k records page by page.

#### 6.2.3 e-GP adapter

1. Open `https://egpkenya.go.ke/tender`. Capture `get-ten-tab-tender-details` responses as the list loads.
2. Go through the **Active** tab pages using the paginator (click "Next" / "Go to page"). Capture each page's JSON. Apply the **category gate** (§9.0): keep *Consultancy Services*, *Non Consultancy Services* and Goods tenders that look like software or are unclear. If the list's search/filter panel supports a category filter, use it only if Goods tenders and registration calls (§9.5) are still seen.
3. For each software tender: click *View Tender Notice*, capture the `get-tender-details` response (plus the DOM text as a backup), save the notice as **PDF** (`page.pdf()`) for the record, then go back.
4. Documents: click *Download Document* where it is shown, and handle the download. If the notice page lists more attachments, download each one.
5. Every run: check the **Terminated** tab for tenders we track and mark them `CANCELLED`.
6. Opening reports: for software tenders whose closing date has passed, look in the **Opened Bid(s)** tab, open *View Tender Opening Report*, and capture `view-tender-opening-report-details`.
7. Contracts: page through `/contract`, newest first, until records older than the last run.
8. Keep the **numeric e-GP Tender ID** as the portal key. Never build hash-token URLs by hand.

#### 6.2.4 Cross-portal de-duplication

The same tender can appear on both portals. Match on a normalised `tender_ref` (upper-case, remove spaces and punctuation) **plus** procuring entity, **or** title similarity of at least 0.92 with the same closing date. Keep one `tender` record with two `tender_source` rows.

### 6.3 Document processor

1. Detect file type with magic bytes (not the extension).
2. Convert `.doc`, `.xls` and `.rtf` to modern formats or PDF using headless LibreOffice.
3. Extract text per page (PyMuPDF). If a page has fewer than 50 characters of text, run OCR on it (`ocrmypdf --skip-text`).
4. Detect sections using headings typical of Kenyan Standard Tender Documents (PPRA templates): *Invitation to Tender, Instructions to Tenderers, Tender Data Sheet, Evaluation and Qualification Criteria, Schedule of Requirements / Terms of Reference, Technical Specifications, Price Schedule, Forms*.
5. Chunk by section (about 1,000 tokens, 15% overlap), keeping page numbers. Embed and store in `doc_chunk`.
6. Unzip archives into their own temporary folder, with a size limit (200 MB) and a file-count limit (500), and never run any file inside them.

### 6.4 Requirement extractor — see §10

### 6.5 Eligibility and fit engine — see §11

### 6.6 Portfolio indexer — see §12

### 6.7 Bid-pack generator — see §13

### 6.8 Notification service — see §14

### 6.9 Admin API and dashboard

> **Release:** the dashboard is in **R2** (FR-046). In R1, wherever this document says "dashboard", the same action is done with Telegram commands.

Screens: **Pipeline** (tonight's tenders by status), **Deadline Board**, **Staff** (pseudonymous role profiles, commitments), **Training set**, **Tender detail** (documents, extracted requirements, decision, evidence, timeline), **Compliance Register** (documents and expiry dates), **Portfolio** (indexed projects), **Runs** (crawl history, errors, HAR links), **Knowledge base** (statistics, §15), **Settings** (keywords, thresholds, recipients).

API (Django REST Framework, OAuth2/OIDC login for staff):

| Method | Path | Purpose |
|---|---|---|
| GET | `/tenders?status=&portal=&closing_before=` | List tenders |
| GET | `/tenders/{id}` | Full record with provenance |
| POST | `/tenders/{id}/decision` | Pursue / Skip / Watch (with reason) |
| POST | `/tenders/{id}/regenerate-pack` | Rebuild draft |
| POST | `/portfolio/reindex` | Re-index GitHub (if enabled) |
| GET/POST | `/portfolio/projects` | Manual portfolio projects and screenshots (§12.0) |
| GET/POST | `/staff` | Pseudonymous key-staff profiles and commitments (§11.6, §12.3) |
| GET/POST | `/compliance` | Compliance Register: status, dates, figures (§12.3) |
| GET/POST | `/training` | Training Census, progress per tender, exclusions, verification sample (§8.3) |
| GET/POST | `/registrations` | Supplier-registration tracker per procuring entity (§9.5) |
| GET | `/rfq-targets` | RFQ Target List (§15.9) |
| GET/POST | `/entities/{id}/website`, `/entities/{id}/registration-info` | Official website and latest registration-info check (§9.6) |
| POST | `/corrections` | Record a correction (§15.7) |
| GET | `/runs` | Crawl run history |
| POST | `/outcomes` | Record our bid result (§15.4) |

---

## 7. Data Model

PostgreSQL. All timestamps are `timestamptz`, stored in UTC and shown in Africa/Nairobi. Main tables:

```sql
-- Procuring entities
CREATE TABLE procuring_entity (
  id              bigserial PRIMARY KEY,
  name            text NOT NULL,
  name_normalised text NOT NULL UNIQUE,
  type            text,              -- ministry, county, state corporation, university, NG-CDF...
  county          text,
  egp_pe_code     text,
  ppip_pe_id      bigint
);

-- One logical tender (de-duplicated across portals)
CREATE TABLE tender (
  id                    bigserial PRIMARY KEY,
  title                 text NOT NULL,
  tender_ref            text,
  tender_ref_normalised text,
  pe_id                 bigint REFERENCES procuring_entity(id),
  category              text,      -- Goods, Works, Consultancy Services, Non Consultancy Services
  method                text,      -- Open Tender, RFQ, RFP, EOI, Framework Agreement...
  is_agpo               boolean,
  agpo_group            text,
  published_at          timestamptz,
  clarification_deadline timestamptz,
  closing_at            timestamptz,    -- submission end
  opening_at            timestamptz,
  bid_validity_days     int,
  tender_security_text  text,
  tender_security_amount numeric(18,2),
  performance_security_text text,
  envelope_type         text,      -- single / two-envelope
  tech_eval_method      text,      -- yes/no basis, scored (passmark)
  passmark              numeric(5,2),
  status                text NOT NULL DEFAULT 'OPEN', -- OPEN, CLOSED, CANCELLED, OPENED, AWARDED
  submission_method     text,      -- EGP, PHYSICAL, EMAIL (§13.7)
  method_code           text,      -- OPEN, EOI, RFP, RFQ, RESTRICTED, REGISTRATION, TWO_STAGE, FRAMEWORK, SINGLE_SOURCE_INTENT, DIRECT, NEGOTIATION, E_AUCTION, DESIGN, OTHER (§9.7)
  is_invitation_only    boolean DEFAULT false,  -- RFQ / restricted tender (§11.7)
  is_registration_call  boolean DEFAULT false,  -- supplier registration / prequalification call (§9.5)
  submission_venue      text,
  pre_bid_meeting_at    timestamptz,
  pre_bid_mandatory     boolean,
  site_visit_at         timestamptz,
  site_visit_mandatory  boolean,
  is_software           boolean,
  software_confidence   numeric(4,3),
  software_subtype      text[],    -- §9.3
  first_seen_at         timestamptz NOT NULL DEFAULT now(),
  last_changed_at       timestamptz,
  content_hash          text
);
CREATE INDEX ON tender (closing_at) WHERE status = 'OPEN';
CREATE INDEX ON tender (tender_ref_normalised);

-- Where the tender was seen (one row per portal)
CREATE TABLE tender_source (
  id            bigserial PRIMARY KEY,
  tender_id     bigint REFERENCES tender(id) ON DELETE CASCADE,
  portal        text NOT NULL CHECK (portal IN ('EGP','PPIP')),
  portal_key    text NOT NULL,       -- e-GP numeric Tender ID, or PPIP ocid
  portal_url    text,
  raw_json      jsonb,               -- last captured payload
  first_seen_at timestamptz DEFAULT now(),
  last_seen_at  timestamptz,
  UNIQUE (portal, portal_key)
);

-- Documents and versions
CREATE TABLE document (
  id             bigserial PRIMARY KEY,
  tender_id      bigint REFERENCES tender(id) ON DELETE CASCADE,
  portal         text,
  portal_doc_id  text,
  doc_type       text,      -- TENDER_DOCUMENT, NOTICE, ADDENDUM, TOR, BOQ, PRICE_SCHEDULE, OTHER
  title          text,
  source_url     text,
  storage_key    text NOT NULL,
  mime_type      text,
  sha256         char(64) NOT NULL,
  pages          int,
  ocr_used       boolean DEFAULT false,
  downloaded_at  timestamptz DEFAULT now(),
  superseded_by  bigint REFERENCES document(id),
  UNIQUE (portal, portal_doc_id),
  UNIQUE (tender_id, sha256)
);

CREATE TABLE doc_chunk (
  id          bigserial PRIMARY KEY,
  document_id bigint REFERENCES document(id) ON DELETE CASCADE,
  section     text,
  page_from   int,
  page_to     int,
  text        text,
  embedding   vector(1024)       -- dimension set by the chosen embedding model
);

-- Extracted requirements
CREATE TABLE requirement (
  id              bigserial PRIMARY KEY,
  tender_id       bigint REFERENCES tender(id) ON DELETE CASCADE,
  stage           text NOT NULL CHECK (stage IN ('MANDATORY','TECHNICAL','FINANCIAL','POST_QUALIFICATION','OTHER')),
  code            text,          -- e.g. MR1, TR3.2 as numbered in the tender
  requirement_type text,         -- see §10.3 taxonomy
  text            text NOT NULL,
  normalised      jsonb,         -- e.g. {"min_years":5,"min_value_kes":10000000,"count":3}
  max_score       numeric(6,2),  -- for scored technical criteria
  is_pass_fail    boolean,
  source_document bigint REFERENCES document(id),
  source_page     int,
  source_snippet  text,
  confidence      numeric(4,3),
  lot_no          text DEFAULT 'ALL'   -- §10.6
);

-- Our evidence
CREATE TABLE compliance_item (          -- status only, no documents (§12.3)
  key           text PRIMARY KEY,        -- TAX_COMPLIANCE, ICTA_ACCREDITATION, TURNOVER_AVG_3Y ...
  held          boolean,                 -- true / false (null = unknown)
  number_value  numeric(18,2),           -- for figures: turnover, years, audited-account years
  text_value    text,                    -- e.g. ICTA category and grade, AGPO group
  issued_on     date,                    -- where age matters (CR12)
  valid_until   date,                    -- optional; enables expiry reminders
  updated_by    text,
  updated_at    timestamptz DEFAULT now()
);

CREATE TABLE portfolio_project (
  id             bigserial PRIMARY KEY,
  repo_full_name text UNIQUE,
  name           text,
  client_name    text,
  client_sector  text,          -- government, county, NGO, private...
  contract_value_kes numeric(18,2),
  start_date     date,
  end_date       date,
  status         text,          -- completed, ongoing, maintenance
  description    text,
  modules        text[],
  tech_stack     text[],
  has_reference    boolean,      -- true/false only; contact details are not stored (§12.1)
  has_completion_cert boolean,
  live_url       text,
  last_indexed_at timestamptz,
  embedding      vector(1024)
);

CREATE TABLE portfolio_asset (
  id          bigserial PRIMARY KEY,
  project_id  bigint REFERENCES portfolio_project(id) ON DELETE CASCADE,
  kind        text,      -- SCREENSHOT, COMPLETION_CERT, REFERENCE_LETTER, ARCHITECTURE, USER_MANUAL
  path_in_repo text,
  storage_key text,
  caption     text,
  module      text,      -- e.g. "Revenue collection", "Dashboard", "Login"
  sha256      char(64),
  embedding   vector(1024)
);

CREATE TABLE eligibility_assessment (
  id             bigserial PRIMARY KEY,
  tender_id      bigint REFERENCES tender(id) ON DELETE CASCADE,
  run_at         timestamptz DEFAULT now(),
  verdict        text CHECK (verdict IN ('ELIGIBLE','ELIGIBLE_WITH_GAPS','NOT_ELIGIBLE','NEEDS_REVIEW')),
  fit_score      numeric(5,2),       -- 0–100
  mandatory_met  int, mandatory_total int,
  technical_est_score numeric(6,2),
  summary        text,
  lot            text DEFAULT 'ALL',  -- §10.6
  model_version  text
);

CREATE TABLE requirement_match (
  id               bigserial PRIMARY KEY,
  assessment_id    bigint REFERENCES eligibility_assessment(id) ON DELETE CASCADE,
  requirement_id   bigint REFERENCES requirement(id),
  status           text CHECK (status IN ('MET','PARTIAL','NOT_MET','UNKNOWN','NOT_APPLICABLE')),
  evidence_compliance_key text REFERENCES compliance_item(key),
  evidence_project_id bigint REFERENCES portfolio_project(id),
  evidence_asset_ids bigint[],
  explanation      text,
  confidence       numeric(4,3)
);

-- Outcomes (history and learning)
CREATE TABLE opening_record (
  id          bigserial PRIMARY KEY,
  tender_id   bigint REFERENCES tender(id) ON DELETE CASCADE,
  opened_at   timestamptz,
  bids_received int,
  raw_json    jsonb
);
CREATE TABLE opening_bid (
  id          bigserial PRIMARY KEY,
  opening_id  bigint REFERENCES opening_record(id) ON DELETE CASCADE,
  supplier_name text,
  bid_price   numeric(18,2),
  currency    text DEFAULT 'KES'
);
CREATE TABLE award (
  id            bigserial PRIMARY KEY,
  tender_id     bigint REFERENCES tender(id),
  portal        text,
  contract_no   text,
  supplier_name text,
  amount        numeric(18,2),
  award_date    date,
  start_date    date,
  end_date      date,
  raw_json      jsonb
);
CREATE TABLE our_bid_outcome (
  id           bigserial PRIMARY KEY,
  tender_id    bigint REFERENCES tender(id),
  submitted    boolean,
  our_price    numeric(18,2),
  stage_reached text CHECK (stage_reached IN ('MANDATORY','TECHNICAL','FINANCIAL','AWARDED')),
  failed_reason text,
  regret_letter_storage_key text,
  recorded_by  text,
  recorded_at  timestamptz DEFAULT now()
);

-- Workflow and audit
CREATE TABLE tender_decision (
  id bigserial PRIMARY KEY, tender_id bigint REFERENCES tender(id),
  decision text CHECK (decision IN ('PURSUE','SKIP','WATCH','SUBMITTED')),
  reason text,
  decided_by text,       -- a person, or 'AUTO' for automatic Watch (§11.8)
  decided_at timestamptz DEFAULT now()
);
CREATE TABLE notification (
  id bigserial PRIMARY KEY, tender_id bigint, channel text, recipient text,
  template text, payload jsonb, provider_message_id text, status text,
  sent_at timestamptz, error text
);
CREATE TABLE tender_bundle (
  id bigserial PRIMARY KEY, tender_id bigint REFERENCES tender(id) ON DELETE CASCADE,
  version int NOT NULL, portal_docs_zip_key text, bundle_zip_key text,
  draft_key text, requirements_xlsx_key text, created_at timestamptz DEFAULT now(),
  UNIQUE (tender_id, version)
);
CREATE TABLE tender_channel_ref (           -- where the tender lives in each channel
  tender_id bigint PRIMARY KEY REFERENCES tender(id) ON DELETE CASCADE,
  telegram_chat_id bigint, telegram_topic_id bigint,
  email_thread_message_id text                -- first email's Message-ID, for threading updates
);
CREATE TABLE citation (
  id bigserial PRIMARY KEY, tender_id bigint REFERENCES tender(id) ON DELETE CASCADE,
  draft_version int, anchor text,             -- e.g. "FR1" or "methodology.p3"
  document_id bigint REFERENCES document(id), source_label text,   -- "TD-2"
  pdf_page int, printed_page text, clause text, snippet text,
  verified boolean, match_score numeric(4,3)
);
CREATE TABLE crawl_run (
  id bigserial PRIMARY KEY, portal text, mode text, started_at timestamptz,
  finished_at timestamptz, status text, pages_visited int, tenders_seen int,
  tenders_new int, docs_downloaded int, errors int, har_storage_key text, notes text
);
CREATE TABLE audit_log (
  id bigserial PRIMARY KEY, at timestamptz DEFAULT now(), actor text,
  action text, entity text, entity_id text, details jsonb
);

-- Key staff as pseudonymous role profiles; no names, no documents (§11.6, §12.3)
CREATE TABLE staff_profile (
  id bigserial PRIMARY KEY, code text UNIQUE NOT NULL,   -- e.g. PM-1
  role text, highest_degree text, years_experience int,
  certifications jsonb,          -- {"PMP": true, "PRINCE2": false}
  available boolean DEFAULT true, max_concurrent_bids int DEFAULT 3,
  active boolean DEFAULT true, updated_at timestamptz DEFAULT now()
);
CREATE TABLE staff_commitment (
  id bigserial PRIMARY KEY, staff_id bigint REFERENCES staff_profile(id),
  project text, full_time boolean, start_date date, end_date date
);
CREATE TABLE tender_staff (                  -- who is proposed on a PURSUE tender
  tender_id bigint REFERENCES tender(id), staff_id bigint REFERENCES staff_profile(id),
  proposed_role text, confirmed_by text, PRIMARY KEY (tender_id, staff_id)
);

-- Dated events for reminders (§14.8)
CREATE TABLE tender_event (
  id bigserial PRIMARY KEY, tender_id bigint REFERENCES tender(id) ON DELETE CASCADE,
  kind text,            -- CLARIFICATION_DEADLINE, PRE_BID, SITE_VISIT, CLOSING, OPENING, BID_VALIDITY_END, SECURITY_EXPIRY, REVIEW_WINDOW_END
  at timestamptz, mandatory boolean DEFAULT false, location text,
  source_citation_id bigint REFERENCES citation(id)
);

-- Training records: one per tender learned (§8.3)
CREATE TABLE training_record (
  tender_id bigint PRIMARY KEY REFERENCES tender(id),
  queue_position int,
  status text CHECK (status IN ('QUEUED','DOWNLOADED','EXTRACTED','DONE','FAILED','EXCLUDED')),
  failure_reason text,
  tags jsonb,           -- method, submission, size, duration, financial evaluation, financial demands, buyer type, portal, sub-type, outcome
  submission jsonb,     -- channel and instructions with citations (§8.3.4)
  in_verification_sample boolean DEFAULT false,
  verified_by text, verified_at timestamptz,
  learned_at timestamptz
);

-- Supplier registration with procuring entities (§9.5, §11.7)
CREATE TABLE pe_registration (
  id bigserial PRIMARY KEY, pe_id bigint REFERENCES procuring_entity(id),
  category text,               -- e.g. "ICT software development", "ICT consultancy"
  status text CHECK (status IN ('NOT_REGISTERED','CALL_OPEN','APPLIED','REGISTERED','REJECTED','EXPIRED')),
  call_tender_id bigint REFERENCES tender(id),   -- the registration call we responded to
  applied_at date, valid_from date, valid_to date,   -- usually a financial-year period
  notes text, updated_by text, updated_at timestamptz DEFAULT now()
);

-- Corrections loop (§15.7)
CREATE TABLE correction (
  id bigserial PRIMARY KEY, tender_id bigint REFERENCES tender(id),
  target text,          -- REQUIREMENT, CITATION, VERDICT, GAP_TYPE, ANSWER, CLASSIFICATION
  target_id bigint, correction_type text, old_value jsonb, new_value jsonb,
  made_by text, made_at timestamptz DEFAULT now(), applied_in_prompt_version text
);
```

### 7.1 Facts, evaluation and templates (added in v3.0)

These tables serve FR-071 to FR-074. Every key fact keeps all its values and sources; one is chosen. `tender.closing_at`, `tender.passmark` and `tender.tender_security_amount` stay as display copies of the chosen values.

**Columns added to existing tables**

| Table | Columns | Used by |
|---|---|---|
| `tender` | `doc_family` (`PPRA_IS`, `PPRA_NONCONSULT`, `PPRA_RFQ`, `WB_SPD`, `ENTITY`) | FR-071 |
| `tender` | `work_type`, `nothing_to_build boolean`, `named_supplier` | FR-074 |
| `tender` | `reserved_group`, `reserved_basis` (`FIELD`, `DE_FACTO`, `CONFLICT`) | FR-074 |
| `document` | `origin` (`PE`, `PPRA_TEMPLATE`, `EGP_GENERATED`), `pack_path`, `form_id`, `form_title`, `template_id` | FR-071 |
| `tender_score` | `score_role`, `at_risk_criteria int`, `pass_basis` | FR-030, FR-073 |

```sql
CREATE TABLE tender_fact (
  id          bigserial PRIMARY KEY,
  tender_id   bigint NOT NULL REFERENCES tender(id) ON DELETE CASCADE,
  lot_no      text NOT NULL DEFAULT 'ALL',
  key         text NOT NULL,          -- closing_at, method, tender_security_amount, warranty_months ...
  value       jsonb,
  state       text NOT NULL CHECK (state IN ('STATED','NOT_STATED','TEMPLATE_BLANK',
              'DEFERRED_TO_CONTRACT','NOT_APPLICABLE','PORTAL_ONLY','COMPUTED')),
  source_kind text NOT NULL,          -- ADDENDUM, PORTAL_NOTICE, EGP_COVER, TDS, INVITATION, TOR, MARK_SCORE, TEMPLATE
  precedence  smallint NOT NULL,      -- 1 = strongest
  is_chosen   boolean NOT NULL DEFAULT false,
  decided_by  text,                   -- rule name or person
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_chosen_fact ON tender_fact (tender_id, lot_no, key) WHERE is_chosen;

CREATE TABLE source_citation (     -- not the draft `citation` table above
  id             bigserial PRIMARY KEY,
  requirement_id bigint REFERENCES requirement(id) ON DELETE CASCADE,
  fact_id        bigint REFERENCES tender_fact(id) ON DELETE CASCADE,
  criterion_id   bigint,              -- foreign key to evaluation_criterion(id), added once that table exists
  document_id    bigint NOT NULL REFERENCES document(id),
  page           int,                 -- PDF page; null for spreadsheets
  sheet          text,
  snippet        text NOT NULL,
  match          text NOT NULL CHECK (match IN ('EXACT','NEAR','NOT_FOUND')),
  CHECK (num_nonnulls(requirement_id, fact_id, criterion_id) = 1)
);

CREATE TABLE open_question (
  id          bigserial PRIMARY KEY,
  tender_id   bigint NOT NULL REFERENCES tender(id) ON DELETE CASCADE,
  kind        text NOT NULL,          -- CONFLICT, MISSING, AMBIGUOUS
  question    text NOT NULL,
  fact_key    text,
  status      text NOT NULL DEFAULT 'OPEN'   -- OPEN, ASKED, ANSWERED, DROPPED
);

CREATE TABLE tender_lot (
  tender_id        bigint NOT NULL REFERENCES tender(id) ON DELETE CASCADE,
  lot_no           text NOT NULL,
  title            text NOT NULL,
  security_kes     numeric(18,2),
  security_kind    text,              -- GUARANTEE, DECLARATION, NONE, UNCLEAR
  security_issuers text[],            -- BANK, INSURER, ...
  security_channel text,              -- PAPER_ORIGINAL, UPLOAD, DIGITAL_VIA_EGP, UPLOAD_AND_PAPER
  max_lots_awarded int,
  PRIMARY KEY (tender_id, lot_no)
);

CREATE TABLE evaluation_table (
  id           bigserial PRIMARY KEY,
  tender_id    bigint NOT NULL REFERENCES tender(id) ON DELETE CASCADE,
  lot_no       text NOT NULL DEFAULT 'ALL',
  component    text,                  -- T07: A and B, scored separately
  marks_total  numeric(8,2),          -- T10: 50
  score_total  numeric(8,2),          -- T10: 100
  pass_value   numeric(8,2),
  pass_basis   text CHECK (pass_basis IN ('MARKS','SCORE','ALL_ITEMS')),
  score_role   text CHECK (score_role IN ('RANKS','GATE')),
  weight_technical numeric(5,4),
  weight_financial numeric(5,4)
);

CREATE TABLE evaluation_criterion (
  id          bigserial PRIMARY KEY,
  table_id    bigint NOT NULL REFERENCES evaluation_table(id) ON DELETE CASCADE,
  code        text,
  criterion   text NOT NULL,
  max_marks   numeric(8,2),
  min_score   numeric(8,2),
  bands       jsonb,                  -- [{"if":"3+ projects","marks":10}]
  is_objective boolean,
  requirement_id bigint REFERENCES requirement(id)
);

CREATE TABLE known_template (
  id          bigserial PRIMARY KEY,
  sha256      char(64) UNIQUE,
  name        text NOT NULL,          -- 'SD1 and SD2 self-declaration forms'
  doc_family  text,
  reviewed_by text,
  result      jsonb                   -- reviewed requirements and form fields
);
```

**Which source wins**

| Fact | Strongest to weakest |
|---|---|
| Closing and other dates | Addendum, portal notice, data sheet (TDS), invitation, template. **Alerts use the earliest date until a person confirms** |
| Method and reservation | Addendum, portal field, e-GP cover, data sheet, invitation, template |
| Scoring and pass marks | Addendum, Mark & Score workbook, technical evaluation form, ToR, Section III |
| Scope | Addendum, the entity's own specification, Section III, template |

This order is our recommendation; no tender states one. A tender with no closing date from any source is NEEDS_REVIEW and shown on the Deadline Board as "date missing". A bid passes only if it meets **every** pass mark: total, lot, table and criterion. The documents do not say whether evaluators enforce criterion minimums, so the bot assumes they do and says so.

The SQL in this section defines the tables. They are built as Django models with the same table, column and constraint names. Django's own tables (users, sessions, admin) are added beside them. Unlike the K09 kit, the bot does not use stored procedures: it is an internal tool with many tables, and Django models with bound parameters are enough.

Tables defined next to their feature: `processing_ledger` (§8.4), `tender_link` (§8.6), `capability` (§12.2).

**Object storage layout**

```
tenderscout/
  docs/{portal}/{yyyy}/{tender_id}/{sha256}.{ext}
  notices/{portal}/{tender_id}/{timestamp}.pdf
  portfolio/{repo}/{sha256}.{png|jpg|pdf}
  packs/{tender_id}/v{n}/TechBiz_Bid_Draft_{ref}.docx
  bundles/{tender_id}/v{n}/{ref}_Portal_Documents.zip, {ref}_TenderBundle.zip
  letters/{tender_id}/Clarification_Request_{ref}.docx
  boards/{date}/Deadline_Board_{date}.xlsx, TenderScout_Deadlines.ics
  runs/{run_id}/har.zip, list-p1.png
  ocds/{financial_year}.json(.gz)
```

---

## 8. Pipelines and Scheduling

### 8.1 Daily schedule (Africa/Nairobi)

The main work runs **at midnight**, when the portals are quietest and the bot has the whole night to analyse each tender properly.

> **Changed on 16 December 2026 by the owner (ADR 0051):** PPIP is read **every hour**, and e-GP at **00:00, 08:00, 12:00 and 16:00**. e-GP is read less often because every run opens its whole Active list, and its exception is for a bot that browses like a person (§3.1.1). Unchanged tenders are skipped (§8.4). The other times below stay. `MAIN_RUN_CRON` and `EGP_RUN_CRON` hold the times.

| Time (EAT) | Job |
|---|---|
| 23:30 | Portfolio re-index (only changed repos, if GitHub is connected) and Compliance Register expiry check, so evidence is current before the main run |
| **00:00** | **Main nightly run.** PPIP discovery, then e-GP discovery (one portal at a time, R1 pacing). Apply the category gate and read-once ledger. Download all documents for new or changed software tenders |
| 00:00 onward | **Per-tender pipeline:** as soon as one tender's documents are downloaded, it goes through processing → extraction → eligibility → draft → **its own notification**. Tenders do not wait for each other (§14.5) |
| 02:00 | **Catch-up run 1** (only if the 00:00 run failed or halted for a portal; see §8.5) |
| 03:30 | Opening reports and contracts/awards for closed tenders (knowledge base) |
| 04:00 | **Catch-up run 2** (same rule) |
| After the last tender is notified (target ≤ 06:00) | **Deadline Board email** (§14.7): the final message of the night, listing **all open tenders by submission deadline, earliest first**. Also posted and pinned in the bot |
| 07:00 | Event reminders (§14.8): closing 7 d / 3 d / 24 h, clarification deadlines, pre-bid meetings, site visits, openings |
| 13:00 (optional, off by default) | Light check for addenda, date changes and cancellations on tenders already being tracked. No new discovery |
| Monday 08:00 | Weekly digest (pipeline, deadlines, market statistics) |

**Time budget:** a normal night has a handful of new software tenders. The go-live night (1 Jan) may have about 100, because every open tender is new to the bot. With 4 LLM workers in parallel, each tender takes roughly 3–6 minutes after download. That is about 2 hours for 100 tenders, well inside the night. Any tender not finished by 06:30 is still completed and notified as soon as it is done. The Deadline Board lists it as "still processing".

**Training before go-live:** until 31 Dec there is no daily run, so the training crawl and the light-history load (§8.3) use the 00:00–06:00 window. After go-live, the light history is refreshed on Sunday nights, after the main run.

### 8.2 Tender state machine

```mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> IGNORED: not software
    DISCOVERED --> DOCS_PENDING: software
    DOCS_PENDING --> PROCESSED: docs parsed
    PROCESSED --> ASSESSED: requirements + eligibility
    ASSESSED --> NOTIFIED: pack + alerts sent
    NOTIFIED --> PURSUE
    NOTIFIED --> SKIPPED
    NOTIFIED --> WATCH
    NOTIFIED --> WATCH: auto (ELIGIBLE, no decision, §11.8)
    NOTIFIED --> NOTIFIED: addendum / date change → re-assess, "UPDATED" email
    PURSUE --> SUBMITTED: /submitted
    SUBMITTED --> CLOSED: closing_at passed
    PURSUE --> CLOSED: closing_at passed
    WATCH --> CLOSED
    SKIPPED --> CLOSED
    CLOSED --> OPENED: opening report found
    OPENED --> AWARDED: contract found
    DISCOVERED --> CANCELLED
    PURSUE --> CANCELLED
```

**Rules for changes:** an addendum, a new document or a changed closing date sends the tender back through processing and creates **pack version v(n+1)**. The team gets an *"UPDATED"* alert that shows what changed (e.g. "Closing date moved from 17 Dec to 23 Dec 2026").

### 8.3 Training data: every software tender since 1 July 2025

Training covers **all** software tenders, of **every procurement method**, published from **1 July 2025** to the day training runs. There is no sample and no quota: the bot first **counts** them, then **learns them one after the other** and records each one, so the organisation knows exactly what was learned.

| Part | What | Uses Claude? | Volume |
|---|---|---|---|
| **A. Full training set (deep)** | **Every** software tender from 1 July 2025 in Consultancy/Non-Consultancy, or in Goods when it is software (§9.0), all methods (open tender, EOI, RFP, RFQ, restricted, framework, two-stage, single-source notices…, §9.7), plus supplier-registration/prequalification calls with an ICT category (§9.5). All documents downloaded; requirements extracted Mandatory → Technical → Financial → Award; **submission method and instructions** recorded | **Yes** | Whatever the count is (e.g. 100); see §8.3.2 for capacity |
| **B. Light history (metadata only)** | From 1 July 2025: PPIP OCDS files for FY 2025/26 and 2026/27, e-GP Closed/Opened lists and contracts. Used to **find** the tenders for Part A and to link awards, opening reports and prices. No AI | **No** | All records in the window |

#### 8.3.0 Training window: from 1 July 2025

All training data, both the deep training set (Part A) and the light history (Part B), is limited to tenders **published on or after 1 July 2025**. That is the date from which suppliers had to register on e-GP and public procurement moved onto the e-GP system.

**Why:**

- Tenders from that date onward follow the **current process**: e-GP submission, the current standard tender documents, envelopes and forms. Older tenders would teach the bot outdated submission steps and requirements.
- The **RFQ Target List** and award statistics reflect how entities buy **now**, under e-GP.
- Smaller crawl and less data to store.

**Trade-off:** about 17–18 months of history at go-live instead of several years, so fewer data points for price and award statistics. These grow every month after go-live.

**Rules:**

- `TRAINING_START_DATE = 2025-07-01` (configurable). Applied to `published_at` (PPIP) and the tender start/advertisement date (e-GP).
- Tenders published before that date are **not** loaded, even if they closed or were awarded later.
- Awards/contracts are loaded only when they belong to a tender in the window, or when the award date is on or after 1 July 2025 and the tender cannot be found (kept for statistics, marked *unlinked*).
- PPIP tenders (used mainly by counties) are included from the same date.

#### 8.3.1 Step 1: count every software tender (the Training Census)

1. Collect every tender published from 1 July 2025 on both portals in Consultancy/Non-Consultancy, and Goods tenders that look like software (§9.0) (from Part B lists and OCDS), plus registration/prequalification calls in any category (§9.5).
2. Classify: keyword rules first, then Claude on the **notice only** (cheap) to confirm software (§9.1–9.2).
3. De-duplicate tenders that appear on both portals (§6.2.4) and link EOI→RFP pairs and re-advertisements (§8.6).
4. Tag each tender (used later for statistics and reporting):

| Tag | Values |
|---|---|
| **Method** | All methods in §9.7 (OPEN, EOI, RFP, RFQ, RESTRICTED, FRAMEWORK, TWO-STAGE, SINGLE-SOURCE INTENT, REGISTRATION, …) |
| **Submission** | e-GP online · physical sealed envelopes · email · mixed (§8.3.4) |
| **Size (value)** | Small (< KES 5M) · Medium (KES 5–50M) · Large (> KES 50M) · Unknown; from stated budget, award value or security/thresholds, marked "estimated" when inferred |
| **Duration** | ≤ 6 months · 6–12 months · > 12 months / multi-year |
| **Financial evaluation** | Lowest evaluated price · QCBS (weights) · Fixed budget / quality only · Not stated |
| **Financial demands** | Bid security amount band; turnover/financial-capacity threshold yes/no |
| **Buyer type** | Ministry/State Department · County · State corporation/regulator · University/hospital · Donor-funded |
| **Portal** | e-GP · PPIP |
| **Sub-type** | §9.3 |
| **Outcome** | Open · closed, no award yet · awarded (winner, amount) · cancelled |

5. Send the **Training Census** to the owner (Telegram + email): the **total count** (e.g. *"112 software tenders since 1 July 2025"*) with a breakdown by method, submission type, portal, buyer type, size and outcome, and the full list as `Training_Census.xlsx`.
6. The owner may exclude a tender that is clearly wrong (`/training exclude <id> <reason>`). No approval is needed to start; learning begins automatically.

#### 8.3.2 Step 2: learn them one after the other

- The tenders go into a **training queue, newest first**, so the most recent knowledge is ready first and Catalogue v1 (18 Dec) reflects current practice.
- Each tender is processed **completely before the next** starts:
  1. download every document (night crawl, R1–R8);
  2. extract requirements Mandatory → Technical → Financial → Award, with citations (§10);
  3. record the **method** (§9.7) and the **submission method and instructions** (§8.3.4);
  4. link the opening report and award where published;
  5. save a **training record** for that tender with its status.
- **Progress is recorded and reported:** each tender's record shows `QUEUED → DOWNLOADED → EXTRACTED → DONE` (or `FAILED` with the reason, e.g. "documents not available on portal", "scanned and unreadable"). A daily Telegram message reports progress, e.g. *"Learned 64 of 112 · 2 failed (retrying) · ETA 3 days"*. `/training` shows the current status at any time.
- **A tender whose documents can't be obtained** is still counted in the statistics from its metadata and is listed as "documents unavailable"; it is never silently dropped.

**Capacity and the Claude subscription.** Each tender takes about 4–6 Claude calls (extraction, missed-items pass, submission/method details, catalogue normalisation).

| Count | Claude calls (approx.) | On the subscription |
|---|---|---|
| 100 tenders | 400–600 | A few days, processed in batches; pauses at usage limits and resumes automatically (§5.4) |
| 300 tenders | 1,200–1,800 | Likely too slow to finish by 28 Dec on a subscription alone |

- Document **downloads** run only at night (00:00–06:00). **Extraction** is not crawling, so it can run day and night.
- If the census is large, or daily progress shows training will not finish by **28 Dec**, switch training to the **API key with the Message Batches API** (decision D11, §22). The rest of the system is unaffected.

#### 8.3.3 Step 3: human check on a sample

The Bid Manager cannot check every tender, so the bot picks a **verification sample of 30**, covering the tags above: every method found, all size bands, buyer types and both portals. RFQs are included.

- The Bid Manager checks these 30 against the documents using the citations (about 15–20 minutes each for full tenders, about 10 minutes for RFQs).
- The checked sample becomes the **gold set**: the test set for the extractor (§19.1) and the source of examples for each tender type.
- Mistakes found are fed through the corrections loop (§15.7). If a type of mistake is found, **all** tenders of that type are re-extracted, not just the sample.
- Every other tender remains **machine-extracted with citations**, so any item can be checked against its source at any time.

**First, the 21 analysed tenders.** Their analyses become test data (FR-075). Every citation was found in its source, but that does not prove an analysis is complete or correct. **A person checks each one before it can be used to pass A2, A5, A13 or A31**, and the check records who and when. Order: T21, T12, T08, T04 (buildable, e-GP or PPRA documents), then T01, T02, T03 (long donor documents), then the rest. For each: is a mandatory item missing, is a threshold wrong, is the pass mark right? Seven tenders (T03, T05, T10, T12, T14, T18, T21) are held back from prompt writing, so they give a fair test.

#### 8.3.4 Submission method: online on e-GP or physical envelopes

For every training tender (and every tender after go-live), the bot records **how the bid must be submitted**, from the notice and the instructions to tenderers, with citations:

| Submission type | What is recorded |
|---|---|
| **e-GP online** | Envelopes (e.g. technical / financial), the online forms, file types and size limits, tender security entry, whether a hard copy is also required |
| **Physical sealed envelopes** | Delivery address, office/tender box, closing time, number of copies (original + N), binding and serialisation rules, separate technical/financial envelopes, envelope labelling text, whether a USB soft copy is required, opening venue |
| **Email** | Address, subject format, file-size limits, encryption/password rules if any |
| **Mixed** | Each part with its own channel (e.g. online submission plus hard copy delivered) |

**Training output: Submission Methods Report.** For all training tenders together and for each procuring entity:

- the share submitted on e-GP vs physically vs by email (by buyer type and by method), e.g. *"Counties: 58% physical; national bodies: 94% e-GP"* (illustrative);
- for each entity: its usual channel, delivery venue, copies required and envelope rules;
- tenders asking for **both** online and hard copy.

**After go-live:** every tender email starts with a **"How to submit"** box right below the verdict (channel, deadline, venue or e-GP steps, copies, labelling, citations). It warns when an entity's tender differs from what that entity usually does. The detailed checklist is in the draft (§13.7).

#### 8.3.5 What training produces (for 18 Dec and 30 Dec)

| Output | Content |
|---|---|
| **Training Census** | Count and breakdown of all software tenders since 1 July 2025 (§8.3.1) |
| **Compliance Catalogue** | Every requirement across **all** learned tenders, by stage and firm/staff level, with counts, **split by method** (§15.5) |
| **Buyer Map and Registration Plan** | Every procuring entity: methods used, whether registration is needed first, registration requirements and **fees** (website checks in December), worth-registering ranking (§15.11) |
| **RFQ Target List** | From **all** learned RFQs and registration calls (§15.9) |
| **Submission Methods Report** | §8.3.4 |
| **Scoring Guide** | How each method is usually marked: criteria, points and pass marks (§11.9.3) |
| **Method Checklists** | One true/false checklist per method (OPEN, EOI, RFP, RFQ, FRAMEWORK, REGISTRATION…), Core and Common items with frequencies (§15.10) |
| **Methods profile** | How many tenders of each method; typical time between publication and closing per method (*"EOIs: median 14 days"*, illustrative), so the team knows how fast each type needs action |
| **Market statistics** | Award values, number of bidders, buyers and timing (§15.2) |

v1 on **18 Dec** uses the tenders learned by then (newest first) and states the count, e.g. *"based on 64 of 112"*. v2 on **30 Dec** covers all of them.

#### 8.3.6 Crawling for training

- Part A: list pages back to 1 July 2025, plus every document of every training tender. At about 5 documents per tender and R1 pacing, roughly 100 tenders take about one night of downloading; larger counts take more nights (00:00–06:00 only).
- Part B: OCDS files for FY 2025/26 and 2026/27 (2 downloads) + e-GP Closed/Opened/Contracts list pages back to 1 July 2025 (lists are newest first, so the crawl stops at the first page older than the start date). The e-GP part follows the conditions in §3.1.1.

### 8.4 Read-once rule (incremental processing)

The bot keeps a **processing ledger** so it never re-reads or re-notifies the same unchanged tender.

```sql
CREATE TABLE processing_ledger (
  tender_id        bigint PRIMARY KEY REFERENCES tender(id),
  fingerprint      char(64) NOT NULL,   -- sha256 of closing_at + document hashes + addenda ids + status
  first_evaluated_at timestamptz NOT NULL,
  last_evaluated_at  timestamptz NOT NULL,
  evaluations      int NOT NULL DEFAULT 1,
  last_notified_pack_version int
);
```

| Situation on a run | What the bot does |
|---|---|
| Tender not in ledger | Full pipeline: download → extract → evaluate → pack v1 → notify |
| In ledger, fingerprint unchanged | **Skip completely** (no download, no LLM call, no message) |
| In ledger, fingerprint changed (addendum, new document, new closing date) | Download only the new/changed files, re-extract, re-evaluate, pack v(n+1), send **"UPDATED"** notice showing what changed |
| Tender **already marked SUBMITTED** changes (addendum, new forms, new date) before closing | Marked **⚠ CHANGED AFTER SUBMISSION**: email + Telegram flagged urgent, showing exactly what changed and whether it **may require resubmitting or amending** our bid (e.g. new form, changed specification, changed security). The Deadline Board shows it at the top until someone acknowledges it (`/ack <id>`) |
| Tender cancelled/terminated | Send one **"CANCELLED"** notice if it was notified before, then stop tracking |
| Closing date passed | Stop discovery checks. The 03:30 job looks for the opening report and award (§8.1, §15.8) |

**Batch behaviour:** if a run finds many new tenders (e.g. about 100 on 1 January, when all currently open tenders count as new), **all of them are evaluated in that run**. Workers start them in order of **closing date, soonest first**, and process them in parallel within the LLM limits. **Every** relevant tender gets its own email and Telegram topic **as soon as it finishes** (§11.4, §14.5). The night ends with the Deadline Board (§14.7).

**Day-one seeding** (see also first-night mode, §8.7): on the go-live run, tenders whose closing date is **less than 3 days away** still get their email (documents, notice details, requirements) but **no draft pack**, because there would not be enough time to prepare a bid. They appear at the top of the Deadline Board.

### 8.5 Missed-run recovery (no tender is ever lost)

A failed night must never lose tenders.

- **Catch-up runs** at 02:00 and 04:00 run **only for a portal whose 00:00 run did not finish successfully** (status `FAILED` or `HALTED`, or never started). A catch-up starts where the failed run stopped. Pages already read are not read again, thanks to the read-once ledger (§8.4).
- **High-water mark:** each portal keeps `last_successful_listing_at`. Discovery always reads back to that time **minus 2 days**, so tenders published while the bot was down are found on the next successful run, even after several missed nights.
- If all three attempts fail, the Deadline Board still goes out, with a red banner: *"e-GP could not be read tonight — check the portal manually"*. The owner gets a Telegram alert with the error and the last screenshot.
- If the server itself was down (no run at all), the scheduler runs a catch-up at start-up when the last successful run is more than 24 hours old.
- Acceptance test A19 (§19.2) simulates a failed portal and checks that nothing is missed.

### 8.6 Linked tenders: EOI → RFP, re-advertisements, lots

**Expression of Interest followed by RFP.** Many software procurements run in two steps: an EOI (shortlisting, no price) and later an RFP sent to shortlisted firms or published openly.

- When a new tender arrives, the bot looks for an earlier tender from the **same procuring entity** with a similar title (similarity ≥ 0.85) or a reference that shares the same root (e.g. `CBK/EOI/001/...` → `CBK/RFP/...`), within the last 12 months.
- If found, the two are linked (`tender_link`, type `EOI_TO_RFP`). The RFP email and Telegram topic say *"Follow-up to the EOI notified on <date>"* and include our decision and outcome for the EOI.
- EOIs get an **EOI-specific draft**: firm profile, relevant experience, key staff summary and the EOI forms. No financial section.

**Re-advertised tenders.** When a tender is cancelled or terminated and a similar one from the same entity appears within 6 months:

- Link them (`READVERTISED`), and put a **"What changed"** box at the top of the new email: closing date, requirements added or removed, thresholds changed, budget/security changed. This is computed by comparing the two extracted requirement sets.
- Re-use the earlier draft as the starting point; the new draft is still fully re-cited against the new documents.

```sql
CREATE TABLE tender_link (
  from_tender_id bigint REFERENCES tender(id),
  to_tender_id   bigint REFERENCES tender(id),
  link_type      text CHECK (link_type IN ('EOI_TO_RFP','READVERTISED','SAME_TENDER_OTHER_PORTAL')),
  confidence     numeric(4,3),
  confirmed_by   text,                -- owner can confirm/reject in Telegram
  PRIMARY KEY (from_tender_id, to_tender_id)
);
```

Lots are covered in §10.6.

### 8.7 First-night mode (go-live, 1 January)

On the first production night every open tender is new, so there may be around **100 relevant tenders**. A separate email for each would bury the team.

**On the first night only** (`first_night_mode: true`, switched off automatically after the run):

- **Full per-tender emails** only for tenders with **estimated score ≥ 70** (`first_night_email_min_score`) **and** mandatory PASS (or fixable before closing), plus every tender closing within **7 days**.
- **All other tenders** are fully processed and archived: Telegram topic, documents, checklist, score. They are listed on the Deadline Board and in the "Best chances" table, and can be emailed on request with `/email <id>`.
- The Deadline Board is sent with a short **first-night summary** at the top: how many tenders were found, how many were emailed and why, and the top 10 by score.
- From the second night on, normal rules apply: one email per new or changed tender (§14.5).

---

## 9. Software-Tender Classification

### 9.0 Category gate (applied first)

| Category | What happens |
|---|---|
| Consultancy Services, Non Consultancy Services | Go to classification |
| Goods | Title, item description and notice text are checked **before any download**. Software or unclear: kept. Clearly not software: dropped |
| Works | Dropped |
| Supplier-registration and prequalification calls, any category | Always kept (§9.5) |

Every dropped tender is logged with its category and reason.

**Why Goods is included.** 9 of 21 real tenders studied in December 2026 use goods-type documents, and one of them is a system we could build (County Assembly of Siaya, asset management). The category was inferred from the document template, because no pack states it. **Before FR-013 is coded, check the real category of those nine tenders on the live list.**
 On 8 Dec 2026, the active software tenders found in these two categories included CBK's ERP Expression of Interest (Non-Consultancy), ORPP's system upgrade RFP (Consultancy) and ICT Authority's Smart Academy portal RFP (Non-Consultancy). This confirms where software development work is advertised.

### 9.1 Two-stage classifier

1. **Rule filter (high recall).** Mark a tender as a *candidate* if the title or description matches the include keywords (Appendix C) and does not match an exclude pattern.
2. **LLM confirmation (precision).** For candidates, send title + PE + category + first 2 pages of the notice to the LLM with the prompt in §9.2. Accept if `is_software=true` and confidence ≥ 0.6. Tenders between 0.4 and 0.6 are not processed further. They are listed in a **"Possible software tenders, please check"** section of the Deadline Board, with links. The owner can promote one with `/promote <id>`, which runs the full pipeline.

### 9.2 Classification prompt (summary)

> You classify Kenyan public tenders. Return JSON: `{is_software: bool, confidence: 0–1, subtypes: [...], reason: string}`. Software means work where the supplier designs, develops, customises, implements, integrates, hosts, licenses, supports or maintains software, systems, apps, portals, databases or digital platforms. Pure hardware supply, printing, cabling or furniture is NOT software unless software implementation is a main deliverable. "Supply, installation and commissioning" of a *system* counts only if the system is software-based (ERP, HMIS, revenue, CCTV analytics software ...).

### 9.3 Sub-types (for routing and matching)

`REGISTRATION_CALL` (§9.5), `CUSTOM_DEVELOPMENT, WEB_PORTAL, MOBILE_APP, ERP, REVENUE_COLLECTION, HMIS_HEALTH, EDUCATION_LMS, DOCUMENT_MANAGEMENT, INTEGRATION_API, DATA_ANALYTICS_BI, AI_ML, CYBERSECURITY, HOSTING_CLOUD, LICENSING_SUBSCRIPTION, SUPPORT_MAINTENANCE, SYSTEM_AUDIT_CONSULTANCY, GIS, PAYMENTS_FINTECH, OTHER_SOFTWARE`

#### 9.3.1 Work type and "nothing to build"

Every software-related tender also gets a **work type**: what it really asks for (FR-074). `LICENCES_ONLY`, `SUPPORT_MAINTENANCE` and `HARDWARE_OR_SERVICE` set `nothing_to_build`; those tenders go to a short digest with the reason, stay searchable, and get no draft. A direct award to a named supplier also goes to the digest. 14 of the 21 tenders studied were not buildable by us, so without this step they would crowd out the ones we can win.

### 9.4 Quality target

Build a labelled set of **200 tender titles** (100 software, 100 non-software, including hard cases like "computers and accessories") from the light-history data (§8.3 Part B). Labelling is done by a person from titles alone, so it needs no AI calls. Go-live requires **recall ≥ 95%** and **precision ≥ 80%**. Missing a real opportunity costs more than an extra alert.

### 9.5 Supplier-registration and prequalification calls

Procuring entities periodically invite suppliers to **register on their supplier list** or **prequalify** for a period (often a financial year or two). RFQs (§11.7) are then sent only to firms on those lists. Missing a registration call means missing a whole year of that body's RFQs.

**Detection (bypasses the category gate, §9.0).** Registration calls are often filed under any category, or under several. The bot checks **every** new tender, whatever its category, for registration wording in the title or description, e.g. *registration of suppliers / contractors / consultants / service providers*, *prequalification* or *pre-qualification*, *list of registered suppliers*, *supplier registration for the financial year*. Keywords live in `config/keywords.yaml` (`registration_call`).

**Relevance check.** For matches, the bot downloads the documents and extracts the **list of categories** being registered. The call is relevant if any category covers ICT software, systems, applications, ICT consultancy, web/mobile development, ICT support and maintenance, or similar (Claude confirms against the category list, with citations).

**What the bot produces for a relevant call:**

- A **per-tender email and Telegram topic** with subject `[TenderScout] REGISTRATION CALL | <Procuring entity> | <matching categories> | Closes <date>`, marked **HIGH PRIORITY**.
- The usual cited extraction: requirements (typically company documents, tax compliance, accreditation, experience), the **category codes** to apply for, fees if any, submission method and deadline.
- A **registration draft pack**: requirement checklist with Compliance Register status, forms extracted from the document, company profile section and the categories to tick.
- The entity's **rank on the RFQ Target List** (§15.9), e.g. *"AFA issued 4 software RFQs in the last 12 months (rank 3)"*.
- A row at the **top of the Deadline Board** in a section *"Supplier registration calls open"* (§14.7).

**Registration tracker.** After the team applies, the owner records it with `/registered <PE> applied` and, when approved, `/registered <PE> approved <valid to>`; the registration status and valid-to date are recorded; the letter itself stays in the organisation's records. The tracker (`pe_registration`, §7) feeds the RFQ handling in §11.7. Thirty days before a registration expires, the bot reminds the owner to watch for that entity's next call.

**Non-relevant calls** (e.g. only works or catering categories) are logged and listed only in the weekly digest.

### 9.6 Entity website check: how to register, and fees

**Why.** Many bodies publish their supplier-registration rules, forms and fees only on their **own website**, not on e-GP or PPIP. When an RFQ shows that a body buys software, the bot goes to that body's website to find out how to get onto its list.

**When it runs**

| Trigger | Which entities |
|---|---|
| **December (training):** the top 50 entities in the Buyer Map (§15.11) | Those entities, at night, once each |
| A new RFQ (§11.7) from a body we are **not registered** with (or whose registration is expired/pending) | That body, the same night, after the RFQ email is sent |
| Monthly refresh | The **top 20** on the RFQ Target List (§15.9) that we are not yet registered with |
| Registration expiring in 30 days | That body (§9.5) |
| Owner asks | `/regcheck <entity>` |

The same entity's website is checked **at most once a week**. The result is cached and re-used.

**Step 1: find the official website (and only the official one)**

The bot takes the domain from, in this order:

1. the entity's record in the database, if already confirmed;
2. the **tender documents and notice**: website addresses on the letterhead, and the domain of the procurement email address (e.g. `procurement@afa.go.ke` → `afa.go.ke`);
3. a web search (optional, `SEARCH_API_KEY`), keeping only results whose domain matches the entity's name and an official suffix (`.go.ke`, `.ac.ke`, `.or.ke`, or the domain already seen in its documents).

A domain found by search but not seen in the entity's own documents is **not trusted automatically**. The bot asks the owner once on Telegram (*"Is afa.go.ke the official site of Agriculture and Food Authority? ✅ / ✏️"*), and the answer is stored. Private tender-aggregator sites are never used as sources.

**Step 2: read the site politely (read-only)**

- Same Playwright browser and rules R1–R8 (§3.1), plus the site's `robots.txt`. **At most 30 pages per visit.** Night window only.
- It starts from the home page and follows links whose text or URL suggests procurement, e.g. *Tenders, Procurement, Supply Chain, Suppliers, Supplier Registration, Prequalification, Registration of Suppliers, Downloads, Notices, AGPO*. It also opens linked PDF/Word files from those pages.
- It **never** fills in forms, creates accounts, logs in, uploads anything or pays anything. Website text is untrusted content (§16).

**Step 3: extract what matters, with sources**

Claude reads the collected pages and files and returns, **each with its source** (page URL or file name, page number, snippet, date read):

| Field | Example |
|---|---|
| Registration available? | Yes: "Registration of suppliers for FY 2026/27 – 2027/28" |
| Open now? Deadline | Open, closes 20 Jan 2027 / Closed / Ongoing (any time) / Not stated |
| ICT/software category and code | "ICT-04 Software development and maintenance" |
| Requirements | Certificate of incorporation, CR12, tax compliance, AGPO (if applicable), ICTA accreditation... |
| **Fees** | Amount, what it is for (application, registration, document), whether refundable, payment method, any exemption (e.g. for AGPO groups) |
| How to apply | Online portal / email / physical delivery, address |
| Validity period | e.g. two financial years |
| Contact | Procurement office email/phone as published |

**Rules for fees:** the bot reports **only what the website says**, with its source. If no fee is mentioned, it says *"No fee stated on the website: confirm with the procurement office"*. It **never** assumes registration is free or not free. Whether a stated fee is allowed is for management/legal to judge, not the bot.

**Step 4: deliver**

- The tender's email and Telegram topic get a **"How to register with <entity>"** section (cited, with links), and the same goes into the entity's registration profile.
- If registration is **open now** with an ICT/software category, it is treated as a registration call: a **HIGH PRIORITY** alert and the top section of the Deadline Board (§9.5), with the source marked *"entity website"*.
- The RFQ Target List (§15.9) gains columns: **website**, **registration info found**, **open now**, **fee**.
- **If nothing is found:** the bot says so plainly, gives the procurement contact from the RFQ notice, and attaches a short **ready-to-send enquiry email** (*"We are an ICT firm and would like to be registered on your list of suppliers for software development services. Kindly advise on the process, requirements and any fees."*). A person sends it; the bot never does.

**Data:**

```sql
CREATE TABLE pe_website (
  pe_id bigint PRIMARY KEY REFERENCES procuring_entity(id),
  domain text, source text,             -- DOCUMENTS, EMAIL_DOMAIN, SEARCH, OWNER
  confirmed_by text, confirmed_at timestamptz, last_checked_at timestamptz
);
CREATE TABLE pe_registration_info (
  id bigserial PRIMARY KEY, pe_id bigint REFERENCES procuring_entity(id),
  checked_at timestamptz, found boolean,
  open_now boolean, deadline date, ict_category text, requirements jsonb,
  fee_stated boolean, fee_amount_kes numeric(18,2), fee_details text,   -- refundable, payment method, exemptions
  how_to_apply text, validity text, contact text,
  sources jsonb          -- [{url, file, page, snippet, read_at}]
);
```

### 9.7 Procurement Methods Playbook (software tenders)

Each procurement method has different rules about **who may take part**, **what is submitted** and **when the team must act**. The bot identifies the method of every software tender and handles it with the rule below. The method is shown on every email, Telegram topic and Deadline Board row as a short label (e.g. `OPEN`, `EOI → RFP`, `🔒 RFQ`).

**Source:** Public Procurement and Asset Disposal Act, 2015 (sections as shown). Minimum submission periods are set in the Regulations, not the Act. The bot always uses the **actual dates in the notice**, never assumed periods.

#### 9.7.1 The methods and how the bot handles each

| # | Method (label) | Who can take part | How software work uses it | Bot handling | When to act |
|---|---|---|---|---|---|
| 1 | **Open tender** (`OPEN`), national or international; may be AGPO-reserved (s.91, s.96–98) | **Anyone** who meets the requirements; advertised publicly | Systems, portals, apps, ERP supply/implementation, support contracts | Full pipeline: documents → requirements → verdict → draft → email/topic → Deadline Board | Decide Pursue/Skip **within 3 days** of the notice; send clarifications before the clarification deadline; submit **at least 24 h before closing** |
| 2 | **Request for Proposals via Expression of Interest** (`EOI → RFP`), consultancy selection (s.116–127) | EOI: **anyone**. RFP: **only shortlisted firms** (at least six shortlisted, or at least three if fewer than six apply, s.121(3)) | Most consultancy-type software work: system development, design, audits, ICT strategy | EOI gets an **EOI draft** (firm profile, experience, key staff; no price). The follow-up RFP is linked to the EOI (§8.6). An RFP that names us as shortlisted gets the full pipeline | **The EOI is the only door to the RFP.** Respond to every relevant EOI; missing it means we cannot bid later. Watch for the shortlist notification |
| 3 | **Request for Proposals (open RFP)** (`RFP`), QCBS or other selection (s.124) | Anyone, when the RFP is published openly without an EOI stage | Software development and implementation with heavy technical scoring | Full pipeline; shows selection method (QCBS weights, QBS, LCS, Fixed Budget) and pass mark | As open tender. Technical proposal quality decides most of the score, so start the methodology early |
| 4 | **Request for Quotation** (`🔒 RFQ`) (s.105–106) | **Only suppliers invited from the entity's own registered list** (at least three) | Small software jobs, licences, short support, small apps | Invitation-only handling (§11.7) + website check for registration and fees (§9.6) + RFQ Target List (§15.9) | Only if invited: quick turnaround, lowest compliant price wins. If not registered: contact the procurement office now, register at the next call |
| 5 | **Restricted tendering** (`🔒 RESTRICTED`) (s.102) | **Only prequalified tenderers**, or a few known suppliers when the market is small | Specialised systems where only a few firms qualify | Treated as invitation-only (like RFQ). Prequalification calls are caught by §9.5 | The moment to act is the **prequalification call** (at least 14 days to apply, s.94(4)). If the restricted tender is already out and we aren't prequalified, we cannot bid |
| 6 | **Prequalification / supplier registration** (`REGISTRATION`) (s.93–95, entity registers) | Anyone meeting the criteria | Gets us onto lists for RFQs and restricted tenders | High-priority alert, registration draft pack, tracker (§9.5, §9.6) | **Apply before the deadline every time.** This decides a year or more of RFQs/restricted tenders |
| 7 | **Two-stage tendering** (`TWO-STAGE`) (s.99) | Stage 1: anyone (open). Stage 2: **only tenderers retained from stage 1** | Complex systems where the entity can't fully specify the solution up front | Stage 1 draft = **technical proposal without prices**. When stage 2 arrives, it is linked to stage 1 and the draft adds pricing against the final specification | Stage 1: submit a strong technical solution (no price). Stage 2: respond with a priced final tender; you may withdraw without losing security |
| 8 | **Framework agreement** (`FRAMEWORK`) (s.114) | Getting **on** the framework: open tender (at least seven vendors per category). Work **under** it: only framework members, by call-off or mini-competition | Panels for software support, development or ICT consultancy, up to 3 years | Framework tender gets the full pipeline. If we are appointed, the owner records it (`/framework <entity> <category> <valid to>`); later mini-competitions from that entity are linked and flagged *"framework member"* | Bid for the framework itself: it is the entry for **up to three years** of call-offs. Respond to mini-competitions fast; they often have short deadlines |
| 9 | **Single-source selection, notice of intention** (`SINGLE-SOURCE INTENT`) (s.124(12)–(14)) | One supplier, **but** the intention is advertised; **if anyone responds, all interested suppliers are invited to submit proposals** | Continuation of an existing system by its original developer | Alert as **ACT NOW**: response window, the system concerned, and whether we have comparable experience. Ready **response letter** (*"We are interested and qualified..."*). A person sends it | **Respond within the notice period** if we can do the work. A response turns a single-source deal into a competition |
| 10 | **Direct procurement** (`DIRECT`) (s.103–104) | **One chosen supplier only**, negotiated | Proprietary system upgrades, licence renewals with a sole vendor, emergencies | No alert, no draft. Logged for market intelligence (who gets direct contracts, which systems, values) | Nothing to bid. Useful to know which systems are locked to which vendors |
| 11 | **Competitive negotiations** (`NEGOTIATION`) (s.131–133) | **Only tenderers already in that tender** (within 25% above the budget) | Happens when prices tie, exceed the budget, or for urgent needs | Tracked only for tenders we **submitted** (§15.8): if an invitation for a best-and-final offer is received, the owner logs it and the bot sets a reminder | **Best and final offer within seven days** of the request (s.132). Quality may not be reduced |
| 12 | **Electronic reverse auction** (`E-AUCTION`) (s.110–113) | All registered suppliers in the category, only with the Authority's approval | Rare for software (more for standard goods) | Alert if seen in a software category, with the auction time; no draft | Be registered in the category; attend the auction live |
| 13 | **Design competition** (`DESIGN`) (s.100–101) | Anyone, by public advertisement | Rare for software; possible for UI/UX, branding or system design concepts | Full email; draft is a design-brief response. Note: copyright of the top three designs passes to the State; all designs become the entity's property | Decide carefully: the design is given away even if we lose |
| 14 | **Low-value procurement, force account** (s.107–109) | Not competitive for outside firms (low-value is not advertised; force account is done by government staff) | — | Ignored (logged only) | Nothing to do |
| 15 | **Specially permitted procurement** and any other method in the Regulations (s.92(m), s.114A) | As the notice states | Rare | Full email if the notice invites submissions; otherwise logged only. The rules are confirmed per case | Follow the notice; ask the legal adviser if unclear |

#### 9.7.2 How the method is identified

1. The portal's **procurement method field** (e-GP list and notice; PPIP `procurement_method`), mapped to the labels above in `config/methods.yaml`.
2. The **notice and documents**, which can say more than the field: *"two-stage"*, *"shortlisted firms"*, *"notice of intention to use single-source"*, *"framework agreement for a period of three years"*, *"restricted to prequalified"*, *"reserved for AGPO"*, *"mini-competition"*. Claude confirms with a citation.
3. If the field and the documents disagree, the documents win, and the email says so.

`tender.method_code` stores the label (§7). Method-specific outputs: EOI draft, stage-1 draft, single-source response letter, framework membership record.

#### 9.7.4 Donor-funded tenders

Some software tenders are financed by development partners (e.g. the World Bank or the African Development Bank). These often follow the **donor's procurement rules** rather than only the national ones, which can change eligibility, the forms, the evaluation method, the complaint process and sometimes the submission system. The ICT Authority Smart Academy RFP read on 8 Dec 2026 (Appendix G) is World Bank-financed and uses World Bank-style declarations (e.g. non-debarment by the World Bank Group).

**Bot handling:**

- Detect donor funding from the notice (*"source of funds"*, *"financed by"*, *"credit/grant No."*, donor names, donor reference formats such as `KE-<agency>-<number>-<type>`), with citation.
- Label the tender `DONOR: <name>` on the email and board.
- Load an extra **donor checklist** (built during training from donor-funded tenders, §15.10), e.g. donor-specific declarations, beneficial ownership disclosure, eligibility rules on nationality and sanctions, the donor's complaint procedure and standstill period.
- Note in the "How to submit" box if submission is **not** on e-GP (e.g. by email or another system named in the documents).

#### 9.7.3 What the team needs to do, by stage

| Stage | Applies to | Team action | Bot help |
|---|---|---|---|
| **Get on the lists** | RFQ, restricted, framework, e-auction | Register/prequalify with the bodies on the RFQ Target List; bid for frameworks | §9.5, §9.6, §15.9; registration tracker; framework record |
| **Open the door** | EOI → RFP, two-stage stage 1, single-source intent | Respond to EOIs, submit stage-1 technical proposals, answer single-source notices | EOI draft, stage-1 draft, response letter; *ACT NOW* alerts |
| **Compete** | Open tender, RFP, invited RFQ, stage 2, mini-competition | Prepare and submit the bid | Full cited draft, checklists, reminders, Deadline Board |
| **Follow through** | Submitted bids | Opening, negotiations/BAFO, award, review window (14 days, s.167) | §15.8 tracking and reminders |

---

## 10. Document Processing and Requirement Extraction

### 10.1 Where requirements live in Kenyan tender documents

Kenyan tender documents usually follow PPRA standard tender document templates. The extractor SHOULD look first in:

| Stage | Usual location |
|---|---|
| Mandatory / Preliminary | *Section III — Evaluation and Qualification Criteria* (preliminary examination / mandatory requirements), *Tender Data Sheet*, invitation notice |
| Technical | *Evaluation and Qualification Criteria* (technical evaluation, scoring table, pass mark), *Terms of Reference*, *Schedule of Requirements*, *Technical Specifications* |
| Financial | *Evaluation and Qualification Criteria* (financial evaluation), *Price Schedule / Form of Tender*, *Tender Data Sheet* (currency, taxes, award method e.g. lowest evaluated cost, QCBS weights) |
| Post-qualification / due diligence | *Evaluation and Qualification Criteria* (post-qualification), *Tender Data Sheet* |

For consultancy (RFP/QCBS) documents: *Data Sheet*, *Technical Proposal evaluation criteria* (experience, methodology, key experts), and *Financial Proposal*.

### 10.2 Extraction flow

1. Gather the relevant chunks using section titles + vector search for queries like "mandatory requirements", "evaluation criteria", "technical specifications", "price schedule".
2. Send them to the LLM with a **strict JSON schema** (tool/function calling). Long documents are processed section by section and the results merged.
3. **Validate**: every item must have `source_page` and `source_snippet`, and the snippet must be found in the document text (fuzzy match ≥ 0.9). Items that fail are **kept but marked UNVERIFIED** (shown yellow in the draft, §13.5) and logged, so a real requirement is never silently lost.
4. Normalise values (years, money in KES, counts, dates) into `requirement.normalised`.
5. Ask a second, cheaper pass to check for **missed requirements** by listing numbered items in the evaluation section and comparing them with what was extracted.

### 10.3 Requirement taxonomy (`requirement_type`)

| Stage | Types |
|---|---|
| MANDATORY | `REGISTRATION_CERT`, `CR12_DIRECTORS`, `TAX_COMPLIANCE`, `SINGLE_BUSINESS_PERMIT`, `AGPO_CERT`, `ICTA_ACCREDITATION`, `PROFESSIONAL_BODY`, `TENDER_SECURITY`, `FORM_OF_TENDER_SIGNED`, `CONFIDENTIAL_BUSINESS_QUESTIONNAIRE`, `SELF_DECLARATION_NOT_DEBARRED`, `SELF_DECLARATION_ETHICS`, `POWER_OF_ATTORNEY`, `PAGINATION_SERIALISATION`, `BID_VALIDITY`, `MANUFACTURER_AUTHORISATION`, `AUDITED_ACCOUNTS`, `OTHER_MANDATORY` |
| TECHNICAL | `SIMILAR_PROJECTS` (count, value, period, sector), `CLIENT_REFERENCES`, `KEY_STAFF` (role, qualifications, years), `METHODOLOGY_WORKPLAN`, `TECH_SPEC_COMPLIANCE`, `FUNCTIONAL_REQUIREMENT`, `NON_FUNCTIONAL_REQUIREMENT`, `DEMO_PRESENTATION`, `SUPPORT_SLA`, `CERTIFICATION_ISO`, `DATA_PROTECTION_REGISTRATION`, `OTHER_TECHNICAL` |
| FINANCIAL | `PRICE_SCHEDULE`, `FINANCIAL_CAPACITY` (turnover, liquidity), `BANK_STATEMENTS`, `LINE_OF_CREDIT`, `PAYMENT_TERMS`, `CURRENCY_TAX`, `AWARD_METHOD` (lowest evaluated, QCBS weights) |
| POST_QUALIFICATION | `DUE_DILIGENCE`, `SITE_VISIT_OFFICE`, `ORIGINAL_DOCS` |

### 10.4 Extraction output schema (JSON)

```json
{
  "tender_summary": {
    "objective": "string",
    "scope_modules": ["string"],
    "duration": "string",
    "evaluation_method": "YES_NO | SCORED | QCBS | LOWEST_EVALUATED",
    "technical_passmark": 70,
    "qcbs_weights": {"technical": 0.8, "financial": 0.2},
    "tender_security": {"required": true, "amount_kes": 200000, "form": "bank guarantee"},
    "key_dates": {"clarification_deadline": "...", "closing": "...", "opening": "..."},
    "submission": "e-GP | physical | email",
    "lots": []
  },
  "requirements": [
    {
      "stage": "MANDATORY",
      "code": "MR4",
      "requirement_type": "TAX_COMPLIANCE",
      "text": "Copy of valid Tax Compliance Certificate",
      "normalised": {"must_be_valid_on": "closing_date"},
      "is_pass_fail": true,
      "max_score": null,
      "source_page": 23,
      "source_snippet": "MR4 Copy of valid Tax Compliance Certificate",
      "confidence": 0.97
    },
    {
      "stage": "TECHNICAL",
      "code": "TR2",
      "requirement_type": "SIMILAR_PROJECTS",
      "text": "At least three (3) similar assignments in the last five years, each of value not less than KES 5M, with completion certificates",
      "normalised": {"count": 3, "within_years": 5, "min_value_kes": 5000000, "evidence": ["completion_certificate"]},
      "is_pass_fail": false,
      "max_score": 20,
      "source_page": 25,
      "source_snippet": "...",
      "confidence": 0.9
    }
  ]
}
```

### 10.5 Prompt rules for the extractor

- Use only text from the supplied chunks. Never invent requirements.
- Keep the tender's own numbering (`MR1`, `TR3.2`).
- If a requirement is unclear, extract it with `confidence < 0.6`. The system shows it as "Needs human check".
- Dates in output use ISO 8601 with `+03:00`.

### 10.6 Tenders with lots

Some tenders are split into **lots** (e.g. Lot 1 "Revenue system", Lot 2 "Hardware"), and each lot may have its own requirements, security and evaluation.

- The extractor detects lots (`lots[]` in the summary schema) and tags every requirement with `lot_no` (or `ALL` for shared requirements).
- Eligibility and fit are calculated **per lot**. The email and Deadline Board show one line per lot, e.g. *Lot 1: ELIGIBLE (fit 78) · Lot 2: NOT ELIGIBLE (hardware supply, outside scope)*.
- The draft covers only lots with verdict ELIGIBLE or ELIGIBLE_WITH_GAPS, and states any rules about bidding for several lots (e.g. "a tenderer may be awarded at most one lot").
- Data model: `requirement.lot_no` and `eligibility_assessment.lot` (§7).

---

## 11. Eligibility and Fit Engine

### 11.1 Matching logic per requirement

| Requirement type | How it is matched |
|---|---|
| Document-type mandatory items (tax compliance, CR12, permit, AGPO, ICTA, etc.) | Look up the matching `compliance_item` (§12.3). **MET** if `held = true` and `valid_until` (if recorded) is after the tender closing date (or after closing + bid validity when the tender says so). If it expires before closing: **PARTIAL** with "Renew before DD/MM/YYYY". If no date is recorded: MET with "expiry date not recorded". |
| Forms and declarations (Form of Tender, self-declarations, questionnaire) | Always **MET (to prepare)**. The pack includes pre-filled templates (§13). |
| Tender security | **PARTIAL** until a bank or insurance guarantee is arranged. The message gives the amount and form needed. |
| AGPO-reserved tenders | Check that the Compliance Register shows a current AGPO certificate **for the reserved group** (youth/women/PWD). If not: **NOT ELIGIBLE**. |
| Similar projects | Vector search over `portfolio_project` + filters (value ≥ min, end date within N years, completion certificate if required, sector). MET if count ≥ required. Pick the best N by similarity. |
| Key staff | Match against pseudonymous staff profiles (`staff_profile`: role, degree, years, certifications true/false, availability). |
| Financial capacity (turnover, etc.) | Compare with `TURNOVER_AVG_3Y`, `AUDITED_ACCOUNTS_YEARS` and `YEARS_IN_BUSINESS` in the Compliance Register. |
| Functional / technical specifications (FR/TR items in the ToR) | Matched against the capability inventory (§12.2) → MET, MET-UNVERIFIED or gap. Gaps are classified per §11.5. They affect the fit score and can make the verdict ELIGIBLE_WITH_GAPS (§11.2), but never NOT_ELIGIBLE on their own. |

### 11.2 Verdict rules

```
if any MANDATORY requirement is a HARD gap,
   or a COMPLIANCE gap whose usual lead time (from the Compliance Catalogue) is longer than the days left to closing:
    verdict = NOT_ELIGIBLE
elif AGPO reservation not satisfied:
    verdict = NOT_ELIGIBLE
elif any MANDATORY is PARTIAL or UNKNOWN or an obtainable COMPLIANCE gap,
     or similar-projects count is short, or any TECHNICAL item is a BUILDABLE gap:
    verdict = ELIGIBLE_WITH_GAPS
elif extraction confidence (average over MANDATORY) < 0.75:
    verdict = NEEDS_REVIEW
else:
    verdict = ELIGIBLE
```

### 11.3 Fit score (0–100)

```
fit = 0.40 * technical_estimate     # estimated technical score % from matched criteria
    + 0.25 * domain_similarity      # best portfolio-project similarity to the scope
    + 0.15 * entity_history         # have we or similar firms won with this PE/sector before (§15)
    + 0.10 * time_feasibility       # days to closing vs typical preparation time (≥10 days = 1.0)
    + 0.10 * value_fit              # estimated value vs our sweet spot (configurable range)
```

Weights live in configuration and SHOULD be tuned after the first 2 months of outcomes.

`technical_estimate` is the **Estimated Score** from §11.9. The Estimated Score is the main number shown to the team. The fit score is used internally for tie-breaks, together with time to closing and value.

### 11.4 Who gets notified

Every relevant software tender gets its **own complete email and Telegram topic** (§14.5, §14.6), so nothing found is hidden. The verdict decides whether a draft is attached and how the alert is marked:

| Verdict | Per-tender email + Telegram topic | Draft bid pack attached | WhatsApp (when enabled) |
|---|---|---|---|
| ELIGIBLE | Yes, marked **ELIGIBLE** | Yes | Yes |
| ELIGIBLE_WITH_GAPS | Yes, marked **ELIGIBLE WITH GAPS**, gap list at the top | Yes | Yes |
| NEEDS_REVIEW | Yes, marked **NEEDS REVIEW** with what is unclear | Yes, with low-confidence items highlighted | No |
| NOT_ELIGIBLE | Yes, marked **NOT ELIGIBLE** with the reasons (cited) | No by default (`draft_for_not_eligible: false`) | No |

> The organisation's request is that the alert says "you can apply because you meet all the requirements". The bot uses that wording **only for ELIGIBLE**. For ELIGIBLE_WITH_GAPS it says what is missing. That keeps the alert honest.

*Decisions are optional:* eligible tenders nobody has decided on are watched automatically (§11.8).

### 11.5 Gap classification: Compliance, Buildable, Hard

Every requirement with status PARTIAL, NOT_MET or UNKNOWN is put into exactly one gap type:

| Gap type | Typical examples | How it is detected | What the bot recommends |
|---|---|---|---|
| **COMPLIANCE** | Tax compliance expired; no ODPC registration; CR12 older than 6 months; missing tender security; no ICTA accreditation | Requirement maps to a Compliance Register item that is `false`, expired or too old | "Obtain/renew X before DD/MM" with the usual issuing body and lead time from the Compliance Catalogue |
| **BUILDABLE** | ToR asks for QR-code document verification, eCitizen SSO, M-Pesa STK push, offline-first mobile data collection, Kiswahili interface — and none of our repos has it | Functional/technical requirement with no matching capability in the **capability inventory** (§12.2), **and** the needed technology is in our stack | "Can be built": short design note, modules affected, effort estimate (S ≤ 1 week, M 1–4 weeks, L > 4 weeks), whether a demo/screenshot can be ready before closing |
| **HARD** | Average turnover ≥ KES 195M; 10+ years in business; one contract ≥ KES 135M; staff with 10+ years who we don't have | Thresholds compared with Compliance Register figures (turnover, years in business), portfolio contract values and staff profiles | "Cannot close before deadline". Suggest a **joint venture / consortium** if the tender allows JVs, otherwise Skip |

**Buildable gap rules**

- The LLM receives: the requirement, our capability inventory and `tech_stack`, and the days left to closing. It returns `{buildable: bool, approach, reuse_from_projects[], new_components[], effort: S|M|L, confidence, can_demo_before_closing: bool}`.
- A gap is BUILDABLE only if its effort fits before the demo/closing date, or if the tender only asks for a methodology (no working proof). Otherwise it is reported as HARD with the reason "not enough time".
- Buildable gaps count as **met with risk** in the fit score (50% weight), not as failures.
- In the bid pack, buildable items are written as **proposed enhancements in the methodology**, never as features that already exist.

### 11.6 Team capacity and clashes

Eligible is not the same as doable. If many eligible tenders close in the same week, the team can't prepare all of them, and the same key staff can't be committed to too many projects at once.

- Each key-staff profile in the Compliance Register has `max_concurrent_bids` (default 3) and `current_commitments` (projects in delivery, with end dates).
- Each PURSUE tender records which staff are proposed (taken from the draft's key-personnel section, confirmed by the Bid Manager).
- The bot flags a **clash** when:
  - two or more PURSUE tenders close within **3 days** of each other and need the same key person; or
  - a key person would be over `max_concurrent_bids`; or
  - a tender's expected project period overlaps a staff member's current commitment that the tender requires to be full-time.
- **Bid preparation load:** the bot estimates preparation effort per tender (S/M/L from page count, number of technical criteria and buildable gaps). It warns when PURSUE tenders closing in the same week add up to more than the team's weekly capacity (`BID_CAPACITY_POINTS_PER_WEEK`, set by the Bid Manager).
- Clashes are shown on the Deadline Board (⚠ marker with a short reason) and in the Telegram topic, with a suggestion: *"Consider skipping the lower-fit tender (fit 61) or proposing a different QA lead."*
- The bot only **warns**. People decide.

### 11.7 RFQs and other invitation-only tenders

**Rule:** a tender with method **Request for Quotation** or **Restricted tendering** (§9.7) is marked `is_invitation_only = true`. Under section 106 of the Act the procuring entity gives the request only to suppliers it has registered, so being listed publicly does not mean we can bid (§4.2, observed 8 Dec 2026).

**What the bot does with each RFQ:**

| Our status with that procuring entity (`pe_registration`) | Label in email, Telegram and Deadline Board | Draft pack | Suggested action |
|---|---|---|---|
| **REGISTERED** (valid on the closing date) | 🔒 **Invitation-only: we are registered with <PE>**: check the e-GP account for the invitation | Yes | Check the invitation in e-GP; if it isn't there, contact the entity's procurement office before closing |
| **APPLIED** | 🔒 **Invitation-only: registration with <PE> pending** | Yes | Ask the procurement office about the status and whether we can be invited |
| **NOT_REGISTERED / EXPIRED** | 🔒 **Invitation-only: we are not registered with <PE>**; we cannot bid unless invited | No by default (`draft_rfq_if_not_registered: false`; owner can request with `/pack <id>`) | See the **"How to register"** section from the website check (§9.6): requirements, **fees**, deadline, how to apply; or the ready enquiry email if nothing was found. Watch for their next registration call (§9.5) |

- RFQs still get the **full email** (all documents, notice details, cited requirements), because they show what this entity buys and asks for.
- The verdict (ELIGIBLE etc.) is still calculated, with the invitation-only label shown **above** it, so the team never mistakes an eligible RFQ for one we can submit.
- Every RFQ from an entity we are not registered with **raises that entity's score** on the RFQ Target List (§15.9).
- When an RFQ we were not invited to is awarded, the bot records the winner, to show who that entity is inviting.

### 11.8 Automatic Watch for undecided tenders

So the bot stays useful even when nobody makes Pursue/Skip decisions, an eligible tender with **no decision** is treated as **WATCH** automatically.

**Rule (configurable in `settings.yaml`):**

```yaml
auto_watch:
  enabled: true
  verdicts: [ELIGIBLE]            # add ELIGIBLE_WITH_GAPS to watch those too
  include_rfq_if_registered: true # RFQs from bodies we are registered with (§11.7)
  delay_hours: 0                  # 0 = applies as soon as the tender is notified
```

- The automatic decision is stored in `tender_decision` with `decided_by = 'AUTO'`, so it is always clear that no person decided.
- **A person's decision always wins.** `/pursue`, `/skip` or `/watch` (or the buttons) replace the automatic Watch at any time. The bot never changes a person's decision back.
- Auto-watched tenders get the **same reminders as Watch** (§14.8): clarification deadline, pre-bid meeting, site visit, closing (7 d / 3 d / 24 h) and opening.
- On the Deadline Board and in the Telegram topic they show **"Watch (auto)"**, so the team can see which tenders still need a real decision.
- **Weekly nudge** (Monday digest): *"5 eligible tenders are on automatic Watch with no decision; the next closes in 4 days."*, with buttons in Telegram to decide quickly.
- Tenders that are NOT ELIGIBLE, NEEDS REVIEW, or RFQs from bodies we are not registered with are **not** auto-watched; they still appear on the Deadline Board, and mandatory events still get reminders.

---

### 11.9 Estimated Score: how evaluators would mark us (out of 100)

**Why it works:** tender evaluation in Kenya is **transparent**. Each tender publishes how bids will be marked: mandatory pass/fail items, a technical scoring table with points and a pass mark, and the financial method (e.g. QCBS 80/20 or lowest evaluated price). Because the criteria are published, the bot can mark us **the way the evaluators would**, using our true/false checklist answers (§15.10), the Compliance Register, staff profiles and portfolio.

**Purpose:** if 20 tenders arrive on 1 January, the team can rank them and **apply only for the best 5**, e.g. those where we score 97/100, instead of spreading effort across all 20.

#### 11.9.1 How the score is calculated

**Step 1: Mandatory gate (pass/fail).** Every mandatory item is checked against our answers.

- All ✅ → **PASS**.
- Any ❌ → **FAIL**: *"Would be disqualified unless fixed: obtain X before closing"*. The score is still shown (greyed) so the team can see what they would get after fixing it.
- Any ❓ (unanswered) → **NOT CONFIRMED** until answered.

**Step 2: Technical score**, from **the tender's own scoring table** (extracted with citations, §10). Each criterion is marked in one of three ways:

| Type of criterion | Examples | How the bot marks it | Shown as |
|---|---|---|---|
| **Objective** | Years in business, number/value of similar projects, staff degrees and years, certifications (PMP, ISO, ICTA), audited accounts | Calculated exactly from our answers, figures and portfolio, using the tender's point bands (e.g. *10+ years = 5 pts, 5–9 = 3*) | **Certain points** |
| **Subjective** | Methodology, work plan, understanding of the ToR, presentation/demo | Not knowable in advance; given an **assumed** share of the points (default **70%**, `score_subjective_assumed_pct`); the Bid Manager can change it per tender | **Assumed points** |
| **Unanswered** | A criterion that depends on a ❓ item | 0 points until answered | **Points waiting for an answer** |

`Estimated technical score = certain points + assumed points`, scaled to 100 if the table's total is different. It is compared with the **pass mark**: *"Estimated 84/100, pass mark 70: passes by 14"*.

**Step 3: Tenders without a scoring table** (RFQs, yes/no technical evaluation): the score is the **share of requirements we meet**, e.g. *"18 of 19 requirements met = 95/100"*.

**Step 4: Financial stage:** **not estimated**, because it depends on other bidders' prices. The email shows the method (e.g. *"QCBS 80/20: technical counts 80%"* or *"Lowest evaluated price wins"*) and, where history exists, typical award values for similar tenders (§15.2).

**What the team sees (email, Telegram topic, draft):**

> **Estimated score: 84/100** · pass mark 70 · Mandatory: 12/12 ✅ PASS
> Certain: 62 · Assumed: 22 (methodology, work plan at 70%) · Waiting for answers: 0
> **Points we miss:** ISO 27001 (−5, TD-2 p. 31 TR4) · Team leader with 10+ years (−3, TR6.1)
> **How to raise it:** propose ARCH-1 as team leader (+3) · financial stage: QCBS 80/20

#### 11.9.2 Ranking: where to focus

- The Deadline Board (§14.7) gets a second table, **"Best chances"**: all open tenders where the mandatory gate is PASS (or would pass with fixes obtainable before closing), **sorted by estimated score, highest first**, with closing date, method and decision.
- The board's main table (sorted by deadline) gets a **Score** column.
- Every tender email subject includes the score: `[TenderScout] ELIGIBLE | 92/100 | <Ref> | <Short title> | Closes <date>`.
- `/top` in Telegram lists the open tenders by score, with buttons to Pursue or Skip.
- Optional: `focus_min_score` (e.g. 80) adds a ⭐ to tenders at or above it, so the team can see at a glance which to apply for.

#### 11.9.3 Learning how bids are marked (training)

During training (§8.3), the bot records **every scoring table** it finds, by method. This gives a **Scoring Guide**:

- the usual criteria and points for each method, e.g. *"RFPs: key staff 30–40 points, experience 15–25, methodology 25–35; pass mark usually 70–75"* (illustrative);
- the criteria that most often cost us points (from our checklist answers);
- default criteria to use when a tender's scoring table can't be read; the email then says *"score based on typical RFP marking"*.

When we bid and the result letter states our technical score, the owner records it (`/outcome`, §15.4). The bot compares it with its estimate and adjusts the assumed share for subjective criteria over time (e.g. from 70% towards our real average).

#### 11.9.4 Limits (shown in every email)

- The score is an **estimate**. Evaluators decide, and subjective criteria are assumed.
- It depends on **accurate true/false answers**. A wrong ✅ gives a falsely high score.
- It covers mandatory and technical stages only; price competition decides the rest.

```sql
CREATE TABLE tender_score (
  tender_id bigint REFERENCES tender(id) ON DELETE CASCADE,
  computed_at timestamptz DEFAULT now(),
  lot text DEFAULT 'ALL',
  mandatory_status text CHECK (mandatory_status IN ('PASS','FAIL','NOT_CONFIRMED')),
  mandatory_met int, mandatory_total int,
  technical_estimate numeric(5,2),       -- out of 100
  certain_points numeric(6,2), assumed_points numeric(6,2), waiting_points numeric(6,2),
  pass_mark numeric(5,2),
  basis text,                            -- TENDER_TABLE, YES_NO_SHARE, TYPICAL_SCHEME
  breakdown jsonb,                       -- per criterion: max, ours, type, citation_id
  PRIMARY KEY (tender_id, computed_at, lot)
);
```

## 12. Organisation Evidence: GitHub Portfolio and Compliance Register

### 12.0 Evidence sources are pluggable (GitHub is optional)

The bot MUST work with or without GitHub. Past-project evidence comes through a common `PortfolioSource` interface with three implementations:

| Source | Status | How projects get in |
|---|---|---|
| **Manual portfolio** (dashboard) | Always on | Staff fill a project form (same fields as `project.yaml`), upload screenshots, and tick true/false for completion certificate and reference letter |
| **GitHub** | **Optional**, switched on by config (`GITHUB_ENABLED`) | Indexer reads `portfolio/project.yaml` and screenshots (§12.1) |
| **Compliance Register** | Always on | True/false status, dates and figures; pseudonymous staff profiles (§12.3) |

**Behaviour when GitHub is not connected, unreachable, or a repo has no `portfolio/` folder**

- The run **never stops or fails** because of GitHub. A GitHub error is logged and reported to the owner on Telegram. The bot uses the last indexed copy if there is one, otherwise only the manual portfolio and the Compliance Register.
- Mandatory-stage checks still run fully (they depend on the Compliance Register, not GitHub).
- Technical requirements with no evidence are marked **"Evidence not available: add before submission"**, not NOT_MET. The tender can still be ELIGIBLE_WITH_GAPS.
- The draft keeps the full structure. Where a screenshot would go, it inserts a clear placeholder: *[INSERT SCREENSHOT for FR-04 Automated audit trail, source requirement: TD-2 p. 51]*.
- The fit score drops the `domain_similarity` part and re-weights the rest, and the email says "portfolio evidence not available".

### 12.1 GitHub portfolio (optional source)

**Access:** create a **GitHub App** owned by the organisation, installed on selected repositories only, with **read-only** permissions: `Contents: Read`, `Metadata: Read`. No write permissions. Store the private key in the secret manager (§16).

**Repository convention (MUST be agreed with engineering and applied to past projects before go-live).** Each delivered project repo contains a `portfolio/` folder:

```
portfolio/
  project.yaml
  screenshots/
    01-login.png
    02-dashboard.png
    03-revenue-collection.png
    ...
  documents/
    architecture.png                (optional; no certificates, letters or contact details in Git)
```

`project.yaml` schema:

```yaml
name: Kilifi County eServices
client: County Government of Kilifi
client_sector: county_government        # national_government | county_government | state_corporation | ngo | private
contract_no: "..."                       # optional
contract_value_kes: 0                    # number, optional but strongly recommended
start_date: 2025-01-15
end_date: 2025-09-30
status: completed                        # completed | ongoing | maintenance
summary: >
  One-paragraph description of the system and outcomes.
modules:
  - Online payments
  - Permits and licences
tech_stack: [Flutter, Laravel, MySQL]
platforms: [web, android, ios]
features:                                # capability inventory: one line per feature the system really has
  - id: payments-mpesa-stk
    text: M-Pesa STK push payments with automatic receipting
    screenshot: screenshots/03-revenue-collection.png
  - id: rbac
    text: Role-based access control with audit trail
  - id: offline-sync
    text: Offline-first mobile data capture with background sync
integrations: [M-Pesa Daraja, eCitizen, KRA eTIMS]   # external systems integrated
security: [MFA, encryption at rest, OWASP testing]
hosting: [on-premise, AWS]
users: "approx. number of users"
live_url: "https://..."                  # optional
evidence:                                # true/false only: no certificates or contact details in Git
  completion_certificate: true
  reference_letter: true
  client_reference_available: true       # the contact itself is kept by the team, not in the repo
screenshots:
  - file: screenshots/02-dashboard.png
    caption: Executive dashboard with live revenue statistics
    module: Dashboard
confidential: false                      # if true, never attach screenshots outside the team
```

**Indexer behaviour:**

1. Nightly: list installation repos and skip any whose default-branch commit SHA hasn't changed.
2. Read `portfolio/project.yaml` and validate against the schema. Invalid files trigger a Telegram warning to the owner naming the repo.
3. Download screenshots (PNG/JPG/WebP, max 10 MB each). Resize copies to a maximum width of 1600 px for documents. Keep the original.
4. Generate a caption with a vision-capable LLM **only if** no caption is given, and mark it as `auto`.
5. Embed `summary + modules + tech_stack` (project) and `caption + module` (asset).
6. Repos with no `portfolio/` folder: index the README only, mark `evidence_quality=low` and **never** claim them as completed contracts.

**Optional live screenshots (MAY):** for projects with `live_url` and a public, non-login page, Playwright captures fresh screenshots monthly into `portfolio_asset` (kind `SCREENSHOT`, `source=live`). Never log into client systems.

### 12.2 Capability inventory (what "we have it in the repo" means)

To check a tender's functional and technical requirements against our development work, the indexer builds a **capability inventory** from three sources, in order of trust:

1. **Declared features** in `project.yaml` (`features`, `integrations`, `security`, `hosting`). Highest trust, written by the team.
2. **Code signals** found automatically in the repo (read-only):
   - dependency files (`package.json`, `pubspec.yaml`, `composer.json`, `requirements.txt`) → frameworks and libraries (e.g. a QR library, a PDF engine, an SMS gateway SDK);
   - route/controller and screen names (e.g. `PaymentController`, `ReportsScreen`) → modules;
   - config and env templates (`.env.example`) → integrations (e.g. `MPESA_CONSUMER_KEY` → M-Pesa Daraja);
   - CI files and Dockerfiles → DevOps and hosting capability.
   These are stored as `capability(source='code', confidence<1)` and shown to reviewers as "detected, please confirm".
3. **README and docs** in the repo. Lowest trust.

```sql
CREATE TABLE capability (
  id          bigserial PRIMARY KEY,
  project_id  bigint REFERENCES portfolio_project(id) ON DELETE CASCADE,
  kind        text,      -- FEATURE, INTEGRATION, SECURITY, HOSTING, TECH
  name        text,      -- e.g. "QR-code document verification"
  source      text,      -- YAML, CODE, README
  evidence_path text,    -- file path in repo or screenshot
  confidence  numeric(4,3),
  embedding   vector(1024)
);
```

Matching a requirement: vector search over `capability` + LLM check → **MET** (declared feature with screenshot), **MET-UNVERIFIED** (code signal only, needs human confirmation), or **gap** (then classified per §11.5). The organisation's **delivery stack across all repos** (e.g. Next.js/React, Flutter/Dart, Laravel/PHP, TypeScript, REST APIs; this is what we build client systems with, not the bot's own language) is the reference used to decide whether a gap is **buildable**.

### 12.3 Compliance Register (yes/no status, no documents)

**Principle:** the bot does **not** store the organisation's certificates, staff CVs or other private documents. It stores only **status values**: *do we hold this? (true/false)*, plus an optional **valid-until date** and a few business figures. The real documents stay in the organisation's own records and are attached by a person at submission time.

This keeps company and staff documents out of the bot, out of Claude, out of email and **out of GitHub**.

**Where it lives and how it is updated**

- Stored in the bot's database (encrypted at application level, §16). It is **never** in the code repository or GitHub. An optional seed file `compliance_status.yaml` may be used once to load values; it lives **only on the server**, is listed in `.gitignore`, and is deleted after import.
- Updated by the owner or Compliance Officer from Telegram or the dashboard, for example:
  - `/comply TAX_COMPLIANCE true 30/06/2027`
  - `/comply ICTA_ACCREDITATION true 31/03/2027 "Systems & Applications, ICTA 3"`
  - `/comply ISO_27001 false`
  - `/comply TURNOVER_AVG_3Y 45000000`
- Every change is written to the audit log (who, when, old → new). `/comply` with no arguments lists all items with status and dates.

**Items (minimum set for go-live)**

| Key | Value | Date tracked | Notes |
|---|---|---|---|
| `CERT_OF_INCORPORATION` | true/false | No | |
| `CR12` | true/false | **Issue date** | Many tenders need one issued within 6 months; bot reminds to request a fresh copy |
| `KRA_PIN` | true/false | No | |
| `TAX_COMPLIANCE` | true/false | **Valid until** | |
| `ETIMS_REGISTERED` | true/false | No | Seen as a requirement (Appendix G) |
| `SINGLE_BUSINESS_PERMIT` | true/false | **Valid until** | |
| `AGPO_CERT` | true/false + group (youth/women/PWD) | **Valid until** | Only if held |
| `ICTA_ACCREDITATION` | true/false + category and grade (text) | **Valid until** | |
| `ISO_9001`, `ISO_27001` | true/false | **Valid until** | |
| `ODPC_REGISTRATION` | true/false | **Valid until** | |
| `EGP_SUPPLIER_REG` | true/false | Check yearly | |
| `AUDITED_ACCOUNTS_YEARS` | number of years available (e.g. 3) | Latest year | |
| `TURNOVER_AVG_3Y` | number (KES) | Year | Business figure, used for HARD-gap checks |
| `YEARS_IN_BUSINESS` | number | — | Or incorporation year |
| `BANK_REFERENCE`, `COMPANY_PROFILE`, `POWER_OF_ATTORNEY` | true/false | Date where relevant | |
| `BID_SECURITY_FACILITY` | true/false + limit (KES) | Valid until | Whether the bank can issue guarantees quickly |

**Key staff as anonymous role profiles (no names, no CVs)**

Key-staff requirements are matched against **pseudonymous profiles**, e.g.:

| Code | Role | Highest degree | Years | Certifications (true/false) | Available |
|---|---|---|---|---|---|
| PM-1 | Project Manager | Bachelor's | 12 | PMP ✓, PRINCE2 ✗ | ✓ |
| ARCH-1 | Solution Architect | Master's | 10 | Cloud architect ✓ | ✓ |
| DEV-1 | Lead Developer | Bachelor's | 7 | — | ✓ |
| QA-1 | QA / Test Lead | Bachelor's | 5 | ISTQB ✓ | ✗ (on project until 03/2027) |

- Set with `/staff PM-1 "Project Manager" bachelors 12 PMP=true PRINCE2=false available=true`.
- **Which real person is PM-1 is known only to the team, outside the bot.** The bot never stores names, ID numbers, CVs or certificates for staff.
- In drafts these appear as *"Proposed Project Manager (PM-1): Bachelor's, 12 years, PMP: insert signed CV, certificates and availability letter"*.
- Because no named personal data is stored, the staff consent process (Appendix H) is **only needed if the organisation later decides to store names or CVs** in the bot.

**How the status is used**

- A requirement is **MET** when the item is `true` and its valid-until date (if recorded) is on or after the tender's closing date. If no date is recorded, it is MET with the note *"expiry date not recorded: check before submitting"*.
- `false` or a past date → a **COMPLIANCE** gap (§11.5).
- Number thresholds (turnover, years, staff experience) are compared with the recorded figures → MET or **HARD** gap.
- The draft lists, for every item, **which real document to attach** (e.g. *"Attach: KRA Tax Compliance Certificate (register: held, valid to 30/06/2027)"*). A person attaches the actual files when submitting.

**Expiry alerts:** to the owner on Telegram and to the Compliance Officer by email, 30, 14 and 3 days before any recorded valid-until date, and immediately when a tender we are pursuing closes after an item's valid-until date. Items with no date recorded get a **monthly** prompt: *"Is TAX_COMPLIANCE still valid? Add the valid-until date for automatic reminders."*


---

## 13. Draft Bid Pack Generation

### 13.1 Output

`TechBiz_Bid_Draft_<TenderRef>_v<n>.docx` (editable Word). A PDF copy MAY be generated for quick viewing on phones.

### 13.2 Structure of the draft

1. **Cover page** — "DRAFT — FOR INTERNAL REVIEW", tender title, reference, PE, portal link, closing date/time, version, generated time.
2. **Tender at a glance** — summary, scope/modules, evaluation method, pass mark, QCBS weights, tender security, key dates, submission method.
2a. **Method checklist and differences** — the same Checklist section as the email (§15.10.3).
2b. **Estimated score** — breakdown per criterion with points, citations and how to raise it (§11.9).
3. **Eligibility verdict** — verdict, estimated score out of 100 (§11.9), and a plain-language reason.
4. **Mandatory requirements checklist** — table: Code · Requirement · Our evidence (file name and expiry) · Status · Action owner. Gaps highlighted.
5. **Technical response matrix** — table: Code · Requirement · Max score · Our response (draft) · Evidence · Estimated score.
6. **Relevant experience** — the best matched past projects (as many as the tender asks for), each with client, value, dates, summary, modules, whether a completion certificate and reference are held (*"attach certificate; add reference contact"*), and **screenshots with captions**.
7. **Draft technical approach** — understanding of the assignment, proposed solution and modules, methodology and work plan (Gantt table), team structure mapped to key-staff requirements, support and SLA. Drafted by the LLM **only from the ToR and our portfolio**, marked as draft text for editing.
8. **Financial section guidance** — price schedule structure copied from the tender, taxes/currency rules, **historical award values for similar tenders** (min / median / max, §15), and a reminder that pricing is decided by management.
9. **Gaps and action list** — every PARTIAL/NOT_MET/UNKNOWN item with owner and deadline (closing minus buffer).
10. **Forms to complete** — list of the tender's own forms (Form of Tender, questionnaire, declarations). Where a form template exists in the tender document, extract that section as a separate editable .docx.
11. **Submission checklist** — e-GP sections/forms or physical delivery details (§13.7).
12. **Clarification questions** — if any, with the deadline; the letter itself is a separate file (§13.8).
13. **Lots** — one verdict per lot, and lot rules (§10.6), when the tender has lots.
14. **Annex A: Source documents register** — every tender document with its short ID (TD-1, TD-2 ...), original file name as on the portal, document type, pages, download date/time, portal URL and SHA-256 fingerprint.
15. **Annex B: Citation index** — every requirement and every factual statement in the draft, with document, page, clause and the exact source snippet.
16. **Annex C: Reviewer verification checklist** — one row per citation with a tick box for the human reviewer ("checked against source: yes/no, initials").

Before item 1, the draft has a notice: *"Prepared automatically by TenderScout. Every item cites its source. Items highlighted yellow have no verifiable source and MUST be checked. This draft must be verified by a person before submission."*

### 13.3 Screenshot selection rules

- **Place each screenshot directly under the functional requirement it proves**, e.g. under *FR-04 Automated audit trail*, not in a gallery at the end. Use the `features[].screenshot` links from `project.yaml`.
- When the tender explicitly asks for screenshots of specific functional requirements, the technical response matrix gets a **Screenshot** column, and every such row MUST show either a mapped screenshot or "Gap: BUILDABLE / HARD".
- Add a numbered red callout box over the exact screen element when `project.yaml` gives coordinates (`highlight: [x, y, w, h]`). Otherwise leave the image clean.
- Prefer screenshots with Kenyan context (KES amounts, Kenyan phone formats, KRA PIN fields) when the tender mentions local integrations.
- Expect that tenders asking for screenshots may later ask for a **live demo**. The pack flags this, with the demo URL from `project.yaml` if there is one.
- Only from projects matched to this tender; maximum 3 per project and 12 per pack.
- Prefer screenshots whose `module` matches a module in the scope (e.g. a "revenue collection" ToR selects revenue screenshots).
- Never include assets from projects marked `confidential: true`. Blur any personal data already flagged in the asset metadata.
- Each screenshot gets a figure caption: *"Figure n: <caption> — <project>, <client>, <year>"*.

### 13.4 Size rules

Keep the .docx **under 15 MB** (compress images to JPEG quality 80, max width 1600 px). Portal documents are never compressed or altered; see §14.5 for how large tenders are split across emails.

### 13.5 Citations and traceability (no invented content)

The draft will be verified by a person before submission. Every item must therefore show where it came from, so the reviewer can check it in seconds.

**Source IDs.** Each tender document gets a short ID in the order it appears on the portal: `TD-1`, `TD-2` ... Files inside a downloaded ZIP get sub-IDs: `TD-3.1`, `TD-3.2`.

**Citation format (in the draft, after every requirement or fact taken from the tender):**

```
FR1 User authentication with role-based access and MFA
[Source: TD-2 «RFP_Integrated_System_Upgrade.pdf», p. 47 (printed p. 45), Section V ToR §4.1, item FR1]
```

- Page = PDF page number; the printed page number is added when it differs, because reviewers often look at printed numbers.
- Clause = the tender's own section/clause/item code when it has one.
- The same citation is also added as a **Word comment** holding the exact source snippet, so the reviewer sees the original wording without opening the PDF.

**Our evidence is cited the same way:**

```
[Evidence: Compliance Register TAX_COMPLIANCE = true, valid to 30/06/2027, updated 08/12/2026]
[Evidence: GitHub org/kilifi-eservices › portfolio/project.yaml › features.payments-mpesa-stk; screenshot 03-revenue-collection.png]
[Evidence: Manual portfolio project #7 › completion certificate held (true)]
[Evidence: Staff profile PM-1 › Project Manager, 12 years, PMP = true]
```

**Rules (enforced in code, not only in the prompt):**

| Rule | How it is enforced |
|---|---|
| Every requirement row carries a citation | The generator refuses to render a requirement without `source_document`, `source_page` and `source_snippet` |
| The snippet really is on that page | Fuzzy match (≥ 0.9) of the snippet against that page's text. If it fails, the item gets a yellow **[UNVERIFIED SOURCE — CHECK]** marker |
| Dates, amounts, pass marks and percentages match the source | Every number in the draft is compared with the extracted value and the snippet. A mismatch blocks generation and is logged |
| Statements about us cite evidence | Any claim about our experience, staff or certificates must reference a Compliance Register item, staff profile, portfolio project or repo path. Otherwise it is not written |
| Drafted prose is labelled as drafted | Methodology and approach text written by the LLM is headed *"Proposed text (drafted by TenderScout) — based on TD-2 pp. 44–52"*, never presented as a quote |
| Buildable gaps are never described as existing features | Written as "Proposed enhancement" (§11.5) |
| Nothing from outside the tender and our evidence | Extraction and drafting prompts receive only tender chunks and our evidence. General knowledge is not used to fill in requirements |

**Measured quality:** acceptance tests A13–A14 (§19.2) check citation coverage and accuracy.

### 13.6 Tender bundle (everything about one tender)

For every relevant tender the bot builds one **tender bundle**. This is what the email and Telegram deliver:

```
<TenderRef>_TenderBundle/
  00_README.html            summary: portal link, all notice fields, key dates, verdict, document register
  01_Portal_Documents/      every file EXACTLY as downloaded, original file names, portal order
     01_<original name>.pdf
     02_<original name>.zip  (original ZIPs kept untouched; their contents also listed in the register)
  02_Portal_Notice/         notice page saved as PDF + captured notice data (JSON)
  03_Draft/                 TechBiz_Bid_Draft_<ref>_v<n>.docx (+ .pdf if enabled)
  04_Requirements/          requirements_<ref>.xlsx: stage, code, text, citation, our status, gap type
  05_Addenda/               addenda in order received (when any)
```

- `01_Portal_Documents.zip` (portal files only, as on the portal) and the full bundle ZIP are both stored in object storage with SHA-256 fingerprints.
- File names keep the portal's original names. A two-digit order prefix is added only so the portal order is kept. Unsafe characters are removed.

### 13.7 Submission checklist: e-GP or physical

The draft is a Word document, but bids are submitted either **on e-GP** (forms and envelopes online) or **physically** (sealed envelopes delivered to a venue, still common for counties on PPIP). Every draft ends with a **Submission checklist** that matches how this tender is submitted.

**A. e-GP submissions**

- The checklist follows the e-GP structure for this tender, using the **exact names shown by e-GP**: envelopes (e.g. *Non-Financial Forms*, *Financial*) and the online forms (e.g. *Evaluation Table, Form of Tender, Price Schedule Form, Schedule of Requirement Form, Tenderer's Information and Confidential Business Questionnaire*, as seen on an e-GP opening report on 8 Dec 2026).
- For each form: what to fill in online, which draft section or real document (from the organisation's records) supplies it, and the files to upload (with file-type and size notes if the notice states them).
- Tender security: type (bank guarantee / insurance / bid-securing declaration), amount, validity date, and where it is entered or uploaded.
- Reminder that e-GP submission needs the organisation's **registered supplier account** and an authorised user, and that final submission must be done **before** the closing time. The checklist suggests finishing at least **24 hours** early.
- The bot never logs into e-GP (R3). Form names are taken from the tender documents and notice. Where the bot can't confirm a form name, it marks the row *"Confirm on e-GP"*.

**B. Physical submissions**

Taken from PPIP fields (`venue`, `submission_methods`) and the tender's instructions:

- Delivery venue and box/office, closing date and time, and opening venue (bidders may attend).
- Number of copies (original + N copies), binding, pagination/serialisation rules, and whether a soft copy (USB) is required.
- Envelope rules: separate technical and financial envelopes, sealing, labelling text, e.g. *"Tender No. X — Do not open before <date/time>"*, with the label generated ready to print.
- A logistics line on the Deadline Board: *"Physical: Kiambu County HQ tender box, Thika, by 10:00. Plan travel."*

**Fees.** If the tender charges a **tender document fee** (PPIP field `tender_fee` or stated in the notice), the checklist shows the amount, how and where to pay, and whether proof of payment must be attached. These items sit next to the tender security. The bot never pays; it only reports what the tender says, with citations.

**C. Email or other submissions:** address, subject line format and file-size limits as stated in the tender.

Each checklist item has a citation like the rest of the draft (§13.5).

### 13.8 Clarification letters

Unclear or contradictory points found during extraction are turned into a **ready-to-send clarification letter**, to be sent **before the clarification deadline**.

- **Sources of questions:**
  - contradictions between documents or sections (e.g. *"ToR §3.2 asks for 3 years of experience; the Data Sheet TR1 asks for 5"*), with both citations;
  - requirements extracted with low confidence or ambiguous wording;
  - missing information (e.g. no pass mark stated, budget unclear, page limits unclear, unclear whether JVs are allowed);
  - hard gaps that a clarification might resolve (e.g. *"Will experience as a subcontractor be accepted?"*).
- **Output:** `Clarification_Request_<ref>.docx` on letterhead (template), addressed to the procuring entity's contact as given in the tender, quoting each clause with its citation. Questions are short, neutral and numbered. Nothing reveals our pricing or strategy.
- **Delivery:** attached to the tender's email and Telegram topic when there are questions. The Deadline Board shows *"Clarification letter ready: send by <date>"*.
- **Sending:** done by a person through the channel the tender specifies (e-GP clarification module, email or letter). The bot **never sends it** to the procuring entity.
- When the entity publishes answers (addendum), the read-once logic treats it as a change (§8.4). The new draft notes which questions were answered.

### 13.9 Approved content library (reusable bid text)

Good proposals reuse text that has already been written well and approved. The bot keeps a small **library of approved sections**, which drafts draw on before writing anything new.

**Sections (examples):** company profile; quality management approach; software development methodology (Agile/SDLC); project management approach; information security and data protection approach; testing/QA approach; training and handover; support and maintenance model with SLA tiers; hosting and backup options; standard CV summaries per role code (PM-1, ARCH-1…, no names); standard answers to common questionnaire items.

**How it works:**

- Each section is stored as text with a **version**, an **owner** and an **approved date**. Only the Bid Manager or owner can approve (`/library approve <id>` or dashboard).
- When drafting, the bot first picks matching library sections (by topic and method), **adapts** them to the tender (names, scope, modules, timelines) and **cites the library version** used: *[Library: Security approach v3, approved 05/01/2027]*. New text is written only where no section fits, and is labelled as drafted (§13.5).
- **After submission**, the owner can mark sections of the final submitted proposal as library candidates (`/library add`). They enter the library as **drafts** until approved.
- Library text is the organisation's own content, so it is stored in the bot's database. It contains no personal data (staff appear only by role code) and no certificates.
- A library section older than 12 months is flagged for review.

```sql
CREATE TABLE library_section (
  id bigserial PRIMARY KEY, topic text, title text, body text,
  methods text[],              -- which procurement methods it suits
  version int, status text CHECK (status IN ('DRAFT','APPROVED','RETIRED')),
  approved_by text, approved_at timestamptz, source_tender_id bigint REFERENCES tender(id)
);
```

---

## 14. Notifications: Telegram, Email and WhatsApp

### 14.1 Channel choice (plug-and-play first)

The notifier uses a **channel interface** (`send_alert(tender, pack, recipients)`), so channels can be switched on or off in configuration without code changes.

| Channel | Setup effort | Attachments | Approval needed | Recommendation |
|---|---|---|---|---|
| **Telegram bot** | Minutes: create the bot with @BotFather, turn on Threaded Mode, paste the token | Yes (documents up to 50 MB through the Bot API) | None | **Day one.** Owner's private archive and control panel |
| **Email (SMTP)** | About an hour: a mailbox such as `tenders@<org-domain>` on the existing Google Workspace or Microsoft 365, app password or SMTP relay | Yes (keep packs < 15 MB) | None | **Day one.** Formal record, easy to forward to management, no message-template rules |
| **WhatsApp Cloud API** | Days to weeks: Meta Business verification, a dedicated phone number, approved message templates, webhook | Yes (document header in template) | **Yes** (business + each template) | **Add when approved.** Start the Meta process now; switch on without code changes |

**Recommended go-live configuration:** `channels: [telegram, email]`, then `[telegram, email, whatsapp]` once Meta approval comes through. Every alert is sent on all enabled channels with the same content and the same draft file.

**Email details:** one complete email per tender, sent as soon as that tender is finished (§14.5). Sent by SMTP over TLS (port 587) using `aiosmtplib`. Add SPF/DKIM for the sending domain so alerts don't land in spam. Reply-to goes to the Bid Manager.

| Channel | Role |
|---|---|
| **Telegram** (private bot, owner only) | Full archive (one topic per tender), commands, decisions, Q&A, Deadline Board (pinned), system alerts |
| **Email** (bid team) | One complete email per tender, nightly Deadline Board, reminders, weekly digest, Compliance Catalogue reports |
| **WhatsApp** (Cloud API) | Phone alerts with pack attached, once approved |

### 14.2 WhatsApp rules (Meta platform)

- Use the **WhatsApp Business Platform Cloud API** with a verified business phone number for the organisation.
- WhatsApp opens a **24-hour customer-service window** whenever a user messages the business number. Free-form messages and media can only be sent inside that window. **Outside the window, only pre-approved template messages can be sent.** Our alerts are business-initiated, so they MUST use an approved **Utility** template.
- Create a utility template with a **document header**, so the draft pack arrives attached to the first message:

**Template name:** `tender_eligibility_alert` (category UTILITY, language `en`)

```
[Header: DOCUMENT — the draft bid pack]

New software tender: {{1}}
Procuring entity: {{2}}
Reference: {{3}}
Closes: {{4}}
Assessment: {{5}}
Fit score: {{6}}/100

{{7}}

The attached file is a DRAFT bid pack for internal review.
Reply PURSUE, SKIP or DETAILS.
```

- `{{5}}` is "Eligible — meets all mandatory requirements" or "Eligible with gaps".
- `{{7}}` is a short line, e.g. "Gaps: tender security KES 200,000; tax compliance expires 20/12/2026."
- Buttons (quick reply): **Pursue**, **Skip**, **Details**.

Other templates: `tender_updated_alert` (addendum or date change), `tender_closing_reminder` (7 d / 3 d / 24 h), `tender_cancelled_notice`.

- When a team member replies (e.g. taps *Pursue*), the 24-hour window opens. The bot can then send the full requirement list, extra files and the PDF version as normal messages.
- Upload the document with the Media endpoint and send it by media ID (preferred over public links, so packs are never exposed on a public URL).
- Recipients and phone numbers live in configuration. Each recipient must **opt in** to receive WhatsApp alerts (store the opt-in record).
- Webhook endpoint: `POST /webhooks/whatsapp` (verify the `X-Hub-Signature-256` header with the app secret). It handles button replies and delivery statuses.
- WhatsApp is optional (§22). If the organisation goes ahead, submit the templates as soon as Meta business verification is complete.

### 14.3 Telegram bot

- Webhook mode at `POST /webhooks/telegram/<secret>` with `secret_token` header validation.
- **Private to the owner only:** the bot answers exactly **one Telegram user ID** (`TELEGRAM_OWNER_USER_ID`). Messages from anyone else are ignored and logged, and the bot is never added to groups (`setMyDefaultAdministratorRights` not used; group joins are refused and the bot leaves). The bid team receives the per-tender emails; the Telegram bot is the owner's private control panel and archive.

**Commands**

| Command | Action |
|---|---|
| `/today` | Software tenders found today, with verdicts |
| `/open` | All open software tenders, sorted by closing date |
| `/tender <ref or id>` | Summary card, requirements, gaps, buttons |
| `/pack <id>` | Send latest draft pack |
| `/pursue <id> [note]`, `/skip <id> <reason>`, `/watch <id>` | Record decision |
| `/gaps <id>` | Gap and action list |
| `/deadlines` | Current Deadline Board (§14.7) |
| `/comply` | Compliance Register: list all items, or set one (`/comply TAX_COMPLIANCE true 30/06/2027`) (§12.3) |
| `/staff` | Pseudonymous staff profiles: list, or set one (`/staff PM-1 ...`) (§12.3) |
| `/stats <keyword or PE>` | Historical awards and prices (§15) |
| `/outcome <id>` | Start a guided form to record our bid result |
| `/status` | Last crawl runs, errors, queue sizes, LLM mode and usage |
| `/rerun <portal>` | Trigger a crawl now |
| `/registrations` | Registration tracker: which procuring entities we are registered with, pending, expiring (§9.5) |
| `/registered <PE> applied\|approved <valid to>\|rejected` | Update our registration status with a procuring entity (§9.5) |
| `/rfqtargets` | Current RFQ Target List (§15.9) |
| `/framework <entity> <category> <valid to>` | Record that we are on an entity's framework (§9.7) |
| `/regcheck <entity>` | Check that entity's website now for supplier-registration information and fees (§9.6) |
| `/pewebsite <entity> <domain>` | Set or correct an entity's official website (§9.6) |
| `/promote <id>` | Run the full pipeline on a "possible software tender" (§9.1) |
| `/ask <ref> <question>` | Ask about a tender; answer cites its sources (§14.6) |
| `/submitted <id>` | Mark a bid as submitted; starts post-submission tracking (§15.8) |
| `/clarify <id>` | Send the clarification letter draft for this tender (§13.8) |
| `/clashes` | Current key-staff and capacity clashes (§11.6) |
| `/training` | Training Census and progress (learned / queued / failed), per-tender status (§8.3) |
| `/email <id>` | Send the full tender email now (e.g. for tenders held back on the first night, §8.7) |
| `/ack <id>` | Acknowledge a ⚠ CHANGED AFTER SUBMISSION alert (§8.4) |
| `/audit add <portal> <ref>`, `/audit report` | Monthly missed-tender audit (§17.4) |
| `/library`, `/library add`, `/library approve <id>` | Approved content library (§13.9) |
| `/buildprogress` | Build progress from the FR register: overall %, per release, current and next FR (during the build, Appendix J.4) |
| `/fullcheck <id>` | Re-analyse one tender with Claude in full mode (§5.4.2) |
| `/buyers`, `/buyers <entity>` | Buyer Map: top entities to register with, or one entity's profile and registration fees (§15.11) |
| `/top` | Open tenders ranked by estimated score, with Pursue/Skip buttons (§11.9) |
| `/checklist <method>` | Show a method's checklist with ✅/❌/❓ and buttons to answer true/false (§15.10) |
| `/training exclude <id> <reason>` | Exclude a wrongly counted tender from training (§8.3.1) |
| `/link <id1> <id2> <type>` | Confirm or create a link between tenders (EOI→RFP, re-advertised) (§8.6) |

**Alert card (Telegram, first post in the tender's topic)** — the same content as the email, condensed, plus inline buttons: `✅ Pursue` `⏭ Skip` `👀 Watch` `📄 Pack` `🔗 Open on portal`.

**End of night:** the Deadline Board (§14.7) is posted in the bot's main chat (outside the tender topics) and **pinned**, replacing the previous night's pin.

### 14.4 Delivery guarantees

- Every send is recorded in `notification` with the provider message ID and status.
- Retry up to 3 times with back-off. If one channel fails, the owner is alerted on Telegram and the other channels still deliver.
- **Idempotency key:** `(tender_id, pack_version, channel, recipient, template)`. The same alert is never sent twice.

### 14.5 Per-tender email (the complete tender in one email)

**When:** each tender's email is sent **the moment that tender's pipeline finishes**. Ten tenders found means ten separate emails, arriving one by one through the night in the order they finish. There is no batching. After the last one, the **Deadline Board** email closes the night (§14.7).

**Subject:** `[TenderScout] <VERDICT> | <Score>/100 | <Tender Ref> | <Short title> | Closes <Thu 17 Dec 2026 11:00>`

**Body (HTML, readable on a phone; the goal is that reading the email = reading the tender on the portal):**

1. **Verdict box:** verdict, **estimated score out of 100**, one-line reason, top gaps (each with citation).
1a. **How to submit** box: e-GP online / physical sealed envelopes / email / mixed; deadline; venue or e-GP steps; copies and labelling; with citations, and a warning if this entity usually submits differently (§8.3.4).
1b. **Checklist** (§15.10.3): the standard checklist for this tender's method with our ✅/❌/❓ answers, then 🆕 New / ➖ Not required / 🔁 Changed items with citations, and true/false questions for new items.
1c. **Estimated score** (§11.9): score out of 100, pass mark, mandatory PASS/FAIL, certain vs assumed points, points we miss and how to raise them.
2. **Open on portal:** direct link to the tender page.
   - PPIP: the tender's page on tenders.go.ke.
   - e-GP: notice URLs carry a session-specific token and may not open later, so the email also shows the **e-GP Tender ID** and the path *Tenders → Active → search by Tender ID*.
3. **All notice details captured from the portal**, in a table (including any **tender document fee** and how to pay it, PPIP `tender_fee`, §13.7): title, reference, procuring entity and address, category, method, source of funds, bidding type, envelope type, technical evaluation method, JV/sub-contracting, tender security, performance security, bid validity, AGPO/reservation, pre-bid meeting / site visit, submission method, and every key date (advertised, clarification deadline, submission start, **closing**, opening). Every portal field the bot captured is shown, not a selection.
4. **Document register:** TD-ID, original file name, type, pages, size, download time. Addenda marked.
5. **Requirements summary:** Mandatory / Technical / Financial / Post-qualification, each item with our status and its citation.
6. **Gaps and actions:** Compliance / Buildable / Hard, with owners and suggested deadlines.
7. **Reviewer note:** draft must be verified before submission; yellow items have no verifiable source.

**Attachments:**

| Attachment | Content |
|---|---|
| `<Ref>_Portal_Documents.zip` | All documents **exactly as they appear on the portal** (original names, original ZIPs untouched, addenda included) |
| `TechBiz_Bid_Draft_<Ref>_v<n>.docx` | The cited draft (not attached for NOT_ELIGIBLE by default) |
| `Clarification_Request_<Ref>.docx` | When there are questions (§13.8) |
| `requirements_<Ref>.xlsx` | Requirement list with citations, status and gap type |
| `<Ref>_Notice.pdf` | Saved notice page |

**Size handling:** mail providers limit message size (commonly about 25 MB per message, check the organisation's provider). Attachments also grow by about a third when encoded. The bot therefore keeps each email under a configurable limit (`EMAIL_MAX_MB`, default 20):

- If everything fits, send one email.
- If not, the **first email** carries the body, draft, requirements and notice, plus as many documents as fit. Follow-up emails **in the same thread** (`In-Reply-To` header), titled *"Part 2 of 3 — portal documents"*, carry the rest. Very large single files (above the limit) are split into numbered ZIP parts. The email stays self-contained, with no external links needed.
- A secure link to the full bundle in storage MAY be added as a convenience (expiring link, organisation sign-in required), but never instead of the attachments.

**Updates:** when an addendum or date change arrives, the new email is sent **as a reply in the same thread**, with subject prefix `UPDATED:`, a "What changed" box at the top, and only the new/changed documents plus the new draft version attached.

### 14.6 Telegram: the owner's private bot, one topic per tender

> **Release:** the private bot, alerts and commands are in R1 (FR-043). Topics are in **R2** (FR-079). Until then each alert, with the portal-documents ZIP, is posted in the main chat.

Everything about every tender is saved in the bot, and the bot is **private to its owner**.

**Setup**

- Create the bot with @BotFather and turn on **Threaded Mode** (topics in the private chat). Telegram added support for bots creating topics in private chats in Bot API 9.4 (February 2026).
- In the BotFather settings, **stop users from creating or deleting topics**, so only the bot manages them.
- Only the owner's Telegram user ID is allowed (§14.3).

**One topic per tender**

- When a tender is first notified, the bot creates a topic **inside the private chat** with `createForumTopic`, named `<closing date> | <ref> | <short title>`, e.g. `17 Dec | ORPP/OT/02/2026-2027 | IPPMS upgrade`. The topic ID is saved in `tender_channel_ref`.
- Each topic holds, in order:
  1. the alert card (same content as the email body, condensed) with buttons: Pursue / Skip / Watch / Open on portal;
  2. **every downloaded document as a separate file** with its original name, plus the `Portal_Documents.zip` exactly as on the portal;
  3. the saved notice page (PDF);
  4. the cited draft (.docx) and requirements (.xlsx);
  5. every later update (addendum, date change, cancellation, reminders, decisions, outcome) as new posts in the same topic.
- **Main chat (no topic):** nightly Deadline Board (pinned), system alerts and command replies. `/tender <ref>` replies with a link to that tender's topic.
- Topics of closed tenders are renamed with a `CLOSED` or `AWARDED` prefix and stay searchable.

**Ask about this tender (Q&A)**

In the main chat, `/ask <ref> <question>`, or replying to the tender's alert card, lets the owner ask about a tender, e.g. *"What is the pass mark?"*, *"Is ICTA accreditation required?"*, *"How many copies for physical submission?"*.

- The answer uses **only that tender's documents** (vector search over its chunks plus the extracted requirements) and our evidence. It never uses general knowledge.
- Every answer ends with its citations in the same format as the draft, e.g. *[TD-2 p. 23, Section III MR4]*. If the documents don't answer the question, the bot says so plainly and suggests adding it to the clarification letter (§13.8).
- Answers are posted in the tender's topic and kept there as part of the record.
- Questions are routed by the tender reference, not by which topic they were typed in, because of the topic-ID bug noted below.

**Known issues and fallback**

- Topics in private bot chats are a recent Telegram feature. Bug reports exist where messages typed inside a topic on some mobile apps reach the bot without the topic ID, and one where sending to a private topic failed after a Bot API update. TenderScout only needs the bot to **post** into topics. Commands work from the main chat and never depend on which topic they were typed in.
- A nightly self-test posts to a test topic. If topic posting fails, the bot switches to the **fallback**: a private supergroup with Topics where the **owner is the only member** besides the bot. This behaves the same way and is just as private. Configure it with `TELEGRAM_FALLBACK_GROUP_ID`.

**Files**

- **File size:** the standard Bot API allows bots to upload files up to 50 MB. Larger files are split into numbered ZIP parts, or the organisation runs a **self-hosted Telegram Bot API server**, which allows much larger uploads.
- Telegram is a convenient archive, but the **master copy** stays in object storage and the database (§7), which are backed up (§16).

### 14.7 Deadline Board: the last email of every night

When **every tender of the night has been notified** (or has failed after retries), the bot sends **one final email**: the **Deadline Board**. Its purpose is to tell the team which bids to work on first. **The earliest submission deadline is always at the top.**

**Trigger:** the per-tender pipelines of a run are grouped (Celery `chord`). The board is sent when the group completes. If something is still running at **06:30**, the board is sent anyway and marks that tender "still processing". Its own email follows when it finishes.

**Recipients:** the same email list as the per-tender emails. It is also posted in the bot's main chat and pinned.

**Subject:** `[TenderScout] Deadline Board — <date> — <N> open tenders, next closes <Fri 11 Dec 10:30>`

**Contents (HTML, phone-readable):**

1. **Tonight in one line:** new tenders found, updated, cancelled; verdict counts; any failures.
2. **The board:** all **open** relevant tenders, both new tonight and earlier ones still open. One row per tender, **sorted by closing date and time ascending**:

| # | Closes (EAT) | Time left | Ref | Title | Procuring entity | Verdict | Score | Decision | Clarification deadline | Tender security | Links |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Fri 11 Dec 10:30 | 2 d 22 h | CBK/EOI/001/2026-2027 | ERP Expression of Interest | Central Bank of Kenya | NEEDS REVIEW | — | Undecided | 07 Dec (passed) | None stated | Portal · Telegram topic · Email |
| 2 | Thu 17 Dec 11:00 | 8 d 23 h | ORPP/OT/02/2026-2027 | IPPMS upgrade | ORPP | ELIGIBLE WITH GAPS | 84/100 | **PURSUE** | … | KES 150,000 | … |

*(Rows are illustrative.)*

   - A second table, **"Best chances"**, lists the same open tenders **sorted by estimated score, highest first** (mandatory PASS first), so the team can pick which to apply for (§11.9.2).
   - Rows are grouped in bands with colour labels: **Closes within 3 days** (red), **4–7 days** (amber), **8–14 days**, **later**.
   - Each row also shows the **submission method** (e-GP, or physical with venue, §13.7), any **lot** verdicts (§10.6), the next **mandatory event** (pre-bid meeting, site visit, §14.8), whether a **clarification letter** is ready (§13.8), and a **⚠ clash** marker when key staff or team capacity clash (§11.6).
   - A short **Submitted bids** section lists tenders awaiting opening or award, with any running **review-window** countdown (§15.8).
   - New tenders from tonight are marked **NEW**, updated ones **UPDATED** (closing date changes are shown as `old → new`).
   - Every row shows the **method label** (§9.7), e.g. `OPEN`, `EOI → RFP`, `🔒 RFQ`, `SINGLE-SOURCE INTENT`. Rows needing urgent action because of the method (single-source intent, EOI deadlines, BAFO requests) are marked **ACT NOW**.
   - RFQs carry the 🔒 label and our registration status with that entity (§11.7).
   - The Decision column shows **Watch (auto)** for eligible tenders nobody has decided on (§11.8).
   - Tenders the team marked **SKIP** go to a short collapsed list at the bottom. Tenders marked **PURSUE** are shown in bold.
   - A tender with a **closing date changed tonight** moves to its new position, and the row says so.
   - The **clarification deadline** is shown because questions to the procuring entity must be sent before it, often a week before closing.
3. **Supplier registration calls open** (shown **first**, above the board, when there are any): procuring entity, matching categories, closing date, our status, RFQ Target List rank (§9.5).
4. **Closed or cancelled since the last board:** removed rows, with the reason.
5. **Compliance warnings:** any Compliance Register item whose valid-until date falls before the closing date of a PURSUE or undecided tender, e.g. "Tax Compliance Certificate expires Sun 20 Dec; tender X closes Tue 22 Dec: **renew before submitting**".

**Attachments:** `Deadline_Board_<date>.xlsx` (same table, sortable) and `TenderScout_Deadlines.ics` (one calendar event per closing date and per clarification deadline, with a 3-day reminder), so deadlines can be added to Outlook or Google Calendar in one click.

**Rules**

- The board is sent **every night**, even when nothing new was found ("No new tenders tonight; 6 open tenders below"). It is the team's daily focus list.
- Ordering uses the **current** closing date after addenda, never the original one.
- **Holiday and weekend warning:** if a tender **closes on, or the working day after,** a Kenyan public holiday or a weekend, or the clarification deadline falls on one, the row shows ⚠ *"Holiday before closing: deliver/submit early"*. This matters most for **physical submissions**, which can't be delivered when offices are closed. Holidays come from the Python `holidays` package (Kenya) plus a manual list in `settings.yaml` for holidays gazetted at short notice.
- Times are always shown in EAT with the day of the week.
- Idempotency: one board per run (`notification` key `(run_id, 'DEADLINE_BOARD')`).

### 14.8 Event reminders

Closing is not the only date that matters. For every tender marked PURSUE or WATCH (including automatic Watch, §11.8) (and for all open tenders where the event is marked *mandatory*), the bot sends reminders by email and Telegram:

| Event | Source | Reminders |
|---|---|---|
| Clarification deadline | Notice / Data Sheet | 3 days and 1 day before; includes the clarification letter if one is ready |
| Pre-bid / pre-proposal meeting | Notice (`Pre-Bid Meeting`) / Data Sheet | 3 days and 1 day before, with venue or online link and whether attendance is **mandatory** |
| Site visit | Notice (`Site Visit`) | 3 days and 1 day before, with location and any mandatory certificate of attendance |
| Bid closing | Notice | 7 days, 3 days, 24 hours (§8.1) |
| Bid opening | Notice | Morning of opening: venue or e-GP opening link; reminder that bidders may attend |
| Bid validity expiry | Bid validity days from closing | 14 days before, in case an extension request comes |
| Tender security expiry | Security validity date | 14 days before |
| Review window after notification (§15.8) | Date our notification letter arrived | Day 1 and 7 days before the window closes |

All dated events are also included in the `.ics` calendar file attached to the Deadline Board (§14.7). If an event is **mandatory** and missing it disqualifies the bid, the reminder is marked **MANDATORY** in red.

---

## 15. Historical Learning: the Tender Knowledge Base

### 15.1 What "learning" means in this system

The system does **not** fine-tune a model. By 1 January 2027 it holds **every software tender since 1 July 2025, learned one by one** (with a 30-tender verified sample) and **light history** (records of past tenders and awards), linked across the lifecycle where data exists (§8.3). After go-live, every tender processed adds to it:

```
Notice (dates, PE, method)
   → Documents (criteria split into Mandatory / Technical / Financial)
      → Opening report (who bid, how many, bid prices)        [e-GP mainly]
         → Award / contract (winner, amount, dates)           [PPIP + e-GP]
            → Our own outcome, if we bid (stage reached, reason)
```

This knowledge is used in three ways:

1. **Navigation knowledge ("where everything lives")** — portal adapters keep a versioned **site map** of what each page/endpoint returns, with tests (§19). Every run checks that endpoints and fields still look the same, and alerts on drift.
2. **Requirement knowledge** — retrieval of similar past tenders improves extraction (few-shot examples from the same PE or sub-type) and gives **requirement frequency statistics**, e.g. "ICTA accreditation seen in 9 of 20 training tenders" (shown as percentages once there are 50+ tenders).
3. **Outcome knowledge** — award and opening statistics for fit scoring and pricing guidance.

### 15.2 Knowledge base outputs (available in dashboard, `/stats` and bid packs)

| Output | Description |
|---|---|
| Requirement frequency by PE / sector / sub-type | How often each requirement type appears |
| Typical pass marks and QCBS weights | By PE type and method |
| Award value ranges | Min / median / max award for similar scope (by sub-type, PE type, year), adjusted to KES |
| Competition level | Median number of bids at opening for similar tenders |
| Winners | Suppliers that most often win similar tenders (business names only) |
| Buyer calendar | Which PEs publish software tenders, and in which months/quarters |
| Time to award | Days from closing to award, by PE type |

### 15.3 Linking awards to tenders

- PPIP: join contracts to tenders through `tender_id` / `ocid`.
- e-GP: join contracts to tenders using normalised reference numbers and title similarity, with PE match. Unmatched awards are still stored and used in statistics by title similarity.

### 15.4 Our own outcomes (closing the loop)

After each tender we bid on, the bid team records the result through `/outcome` or the dashboard: submitted (yes/no), our price, **stage reached** (Mandatory / Technical / Financial / Awarded), reason for failure from the regret letter, and the regret letter itself. This is the only reliable source for *why* we lost. After 3 or more outcomes it feeds into:

- the extraction prompts (e.g. "Similar tenders from this PE disqualified bids for missing pagination"), and
- fit-score weight tuning (§11.3).

### 15.5 Compliance Catalogue (main training output)

The most important result of training is a **complete list of what software tenders require**, so the organisation can obtain missing certificates **before** go-live.

**How it is built**

1. Start from **all learned training tenders** (§8.3); items are tagged with the tender's method (§9.7), so a separate checklist can be shown for RFQs, EOIs, open tenders and so on. After go-live, add every tender processed by the nightly run.
2. Run the extractor (§10) on each one.
3. Group requirements by **stage** (Mandatory, Technical, Financial, Post-qualification/Award) and **level**:
   - **FIRM**: the company (registration, tax, permits, accreditations, accounts, past contracts);
   - **INDIVIDUAL**: key staff (degrees, professional certifications, years of experience, signed CVs, availability letters).
4. Normalise similar wording into one catalogue item (e.g. "valid tax compliance certificate" and "current certificate of tax compliance" become `TAX_COMPLIANCE`).
5. For each item, compute: **frequency** (count of tenders asking for it, e.g. "41 of 112"; % once there are 50+), typical thresholds (e.g. CR12 issued within 6 months, audited accounts for the last 3 years, PM with PMP/PRINCE2), PE types that ask for it, and 2–3 source references (tender and page).
6. Compare with the Compliance Register and staff profiles: **Held / Expiring / Missing**.

**Version 1 starts from the 21 analysed tenders.** `tender/synthesis/compliance-catalogue.yaml` and `METHOD-CHECKLISTS.md` hold their requirements and checklists, with sources. Version 1 is loaded from them and labelled **"sample of 21 tenders"**: the tenders were chosen by us, so the counts show what happens, not how often it happens nationally. The census and learning queue then refresh the counts. The first tender email no longer waits for the census.

**Output (delivered by email; on the dashboard from R2):**

| Column | Example |
|---|---|
| Stage | MANDATORY |
| Level | FIRM |
| Item | ODPC registration (data controller/processor) |
| Frequency | Seen in 41 of 112 training tenders (illustrative) |
| Typical wording/threshold | "Valid ODPC registration under the Data Protection Act 2019" |
| Issuing body | Office of the Data Protection Commissioner |
| Usual lead time | Filled in by the Compliance Officer |
| Our status | Missing |
| Priority | **High** (≥ 30% frequency, or knockout stage) |

**Schedule:** v1 by **Fri 18 Dec 2026** (from the tenders learned by then, newest first; the count is stated), v2 by **Wed 30 Dec 2026** (all census tenders + tenders processed during the pilot). Until there are 50+ tenders, frequency is shown as counts ("7 of 30"). After go-live it is refreshed monthly, with an alert whenever a new requirement type appears in 3 or more tenders in a month.

Appendix G holds a preliminary manual catalogue from tenders that were live on 8 Dec 2026, so the organisation can start now.

### 15.6 Readiness check for 1 January 2027

| Check | Target |
|---|---|
| Training Census sent (count and breakdown) | By 15 Dec |
| All census tenders learned (DONE, or FAILED with reason / EXCLUDED) | 100% by 30 Dec |
| Verification sample checked by the Bid Manager | 30 of 30 |
| Submission Methods Report delivered | 18 Dec (v1), 30 Dec (v2) |
| Method Checklists delivered and answered (no ❓ left on Core items) | v1 18 Dec; all Core items answered by 30 Dec |
| RFQ Target List v1 delivered | 18 Dec (§15.9) |
| Extractor accuracy on the verified sample (mandatory recall) | ≥ 80% (A5) |
| Compliance Catalogue v1 / v2 delivered | 18 Dec / 30 Dec |
| Light history loaded (OCDS + e-GP lists/contracts, metadata only) | Everything published from 1 July 2025 on both portals (§8.3.0) |
| Awards linked to software tenders in light history | ≥ 70% of those with an award |

### 15.7 Corrections loop (learning from mistakes)

Every requirement, citation, verdict and Q&A answer has a **"Wrong?"** button in Telegram, and every row of the requirements sheet has a *Reviewer correction* column.

- **Correction types:** wrong text, wrong page or citation, missed requirement, wrong stage, wrong status (e.g. "we do hold this"), wrong verdict, wrong gap type, wrong answer.
- Each correction is stored (`correction` table: what, old value, new value, who, when, tender) and applied immediately to that tender. The draft is regenerated as a new version, which is noted in the topic.
- **Weekly review:**
  - corrections are grouped by type;
  - recurring patterns are turned into extractor rules or prompt examples (few-shot), with the prompt version recorded;
  - corrected tenders are added to the evaluation set (§19.1), so the same mistake is caught by tests in future.
- **Monthly quality report** to the owner: correction rate per 100 requirements, citation accuracy, classifier misses. The target is a falling trend.

### 15.8 Post-submission tracking

For every tender marked **SUBMITTED** (button in Telegram after the bid goes in):

1. **Opening:** the bot looks for the opening report (e-GP *Opened Bid(s)*) after the opening time and posts in the topic who bid, how many bids, and their prices where published, with our position by price.
2. **Evaluation period:** the bot shows the expected decision date (closing + the evaluation period in the tender, or the typical time-to-award for that entity type from §15.2). It reminds the owner if bid validity is about to expire.
3. **Award notice:** the bot watches contracts/awards on both portals daily. When an award for the tender appears, it posts the winner and amount, marks the tender AWARDED, and asks the owner to record our outcome (§15.4).
4. **Our notification letter:** the owner uploads the letter (award or regret) in the topic. The bot extracts the stage we reached and the reasons given, and records them as our outcome.
5. **Review window:** if we were unsuccessful, the bot starts a countdown for requesting a review by the **Public Procurement Administrative Review Board (PPARB)**. Section 167(1) of the Act gives **14 days from notification of award or from the date of the alleged breach**. Default `REVIEW_WINDOW_DAYS = 14`; the legal adviser should confirm how the organisation counts the days. The bot only reminds; deciding whether to request a review is a legal and management decision.
5a. **Changes after submission:** submitted tenders keep being checked until closing. Any addendum triggers the ⚠ CHANGED AFTER SUBMISSION alert (§8.4); extended closing dates also extend the bid-validity and security-expiry reminders.
6. **If we win:** reminders for performance security and contract signing deadlines stated in the tender, then the project is flagged for addition to the portfolio when complete.

### 15.9 RFQ Target List (which bodies to register with)

**Purpose:** tell the organisation **which procuring entities to register with as a supplier**, so we are invited to their software RFQs.

**How it is built:**

1. **All software RFQs in the light history** (Part B, from 1 July 2025, both portals; keyword-classified, no AI), with requirements from all learned RFQs and registration calls (§8.3).
2. Group by procuring entity and compute, for each:
   - number of software RFQs in the last 6 months and since 1 July 2025;
   - total and typical award values (from contracts/OCDS where linked);
   - number of different winning suppliers (few repeat winners = a small, stable invited list);
   - months in which their RFQs appear;
   - whether a **supplier-registration call** from them has been seen, and when (§9.5);
   - our status in the registration tracker.
3. **Rank** entities by a simple score: `RFQ count (last 6 months) × 2 + RFQ count (earlier, since 1 July 2025) + value band`, with configurable weights.

**Output:** a table emailed to management with the Compliance Catalogue (v1 on **18 Dec 2026**, refreshed monthly) and available through `/rfqtargets`:

| Rank | Procuring entity | Software RFQs (last 6 m / since Jul 2025) | Typical value | Distinct winners | Registration call last seen | Website info (§9.6) | Fee | Our status | Action |
|---|---|---|---|---|---|---|---|---|---|
| 1 | *(example)* | 4 / 7 | KES 0.8–2.5M | 3 | Jun 2026 | Found: registration ongoing, online form | Not stated | Not registered | Apply via website; confirm fee with procurement office |

*(Row is illustrative.)*

**Limits:** registering does not guarantee an invitation; the entity chooses whom to invite. Some entities publish registration details only on their own website, which the website check covers (§9.6). Where nothing is published anywhere, the Action column says *"Send enquiry email"*, with the contact from their latest notice and a ready email.

### 15.10 Method Checklists (true/false) and the per-tender difference view

**Purpose:** when a tender email arrives, the team should first see the **standard checklist for that type of tender**, already ticked with what we have (true) and don't have (false), and then **only what is different** in this tender. That way they don't re-read the whole document to find out what's needed.

#### 15.10.1 Building the checklists (after training)

After training (§8.3), the bot builds **one checklist per procurement method** from all learned tenders of that method, using the Compliance Catalogue (§15.5):

| Checklist | Built from |
|---|---|
| **OPEN**: open tender | All learned open tenders (national/international; AGPO-reserved noted) |
| **EOI**: expression of interest | All learned EOIs |
| **RFP**: request for proposals (incl. the RFP after an EOI) | All learned RFPs |
| **RFQ**: request for quotation | All learned RFQs |
| **FRAMEWORK**: framework agreement | All learned framework tenders |
| **REGISTRATION**: supplier registration / prequalification | All learned registration calls |
| **TWO-STAGE**, **RESTRICTED** | Only if enough examples exist (at least 5); otherwise they use the OPEN checklist and the difference view |

**Which items go into a checklist:**

- **Core items:** asked for in **50% or more** of that method's tenders.
- **Common items:** asked for in **20–49%**.
- Items below 20% are **not** in the checklist, but are recognised and shown as *"New in this tender"* when they appear (§15.10.3).
- The thresholds can be changed in `settings.yaml` (`checklist_core_pct`, `checklist_common_pct`).

Each item has: stage (Mandatory / Technical / Financial / Post-qualification), level (firm / key staff), standard wording, **how often it appears** (e.g. *"38 of 41 RFQs"*), its usual threshold (e.g. *"CR12 issued within 6 months"*), and 2–3 example citations.

**Delivered:** `Method_Checklists.xlsx` (one sheet per method) and in the dashboard, v1 on **18 Dec**, v2 on **30 Dec**, then **refreshed monthly** from new tenders. When an item joins or leaves a checklist, the bot announces it, e.g. *"ODPC registration now appears in 52% of RFPs: added to the RFP checklist as Core."*

#### 15.10.2 Answering the checklists: true or false

Every checklist item is a **true/false question about us**, e.g. *"Valid ICTA accreditation (Systems & Applications)?"*, *"Project Manager with PMP or PRINCE2 available?"*, *"Audited accounts for the last 3 years?"*.

- Items that match the Compliance Register (§12.3) **are the same answer**: set once, used by every checklist. New items create new Compliance Register keys with status **unknown** until someone answers.
- **How to answer:**
  - Telegram: `/checklist RFQ` lists the RFQ checklist with ✅ true / ❌ false / ❓ unknown, with buttons to set each.
  - Dashboard: a checklist page per method with tick boxes.
  - Items with an expiry can take a valid-until date (e.g. `/comply TAX_COMPLIANCE true 30/06/2027`).
- **Unknown (❓) counts as not confirmed:** it shows as a gap until answered and can make a verdict NEEDS REVIEW. The weekly digest lists unanswered items, most frequent first.
- Every answer is logged (who, when, old → new).

#### 15.10.3 What the team sees for each tender

Each tender email, Telegram topic and draft has a **Checklist** section, placed right after the verdict and the "How to submit" box:

**A. Method and standard checklist.** *"Method: RFQ. Standard RFQ checklist (v2, from 41 RFQs)"*, then every Core and Common item with our answer:

| | Item | Our status |
|---|---|---|
| Core | Certificate of incorporation | ✅ true |
| Core | Valid tax compliance certificate | ✅ true (valid to 30/06/2027) |
| Core | CR12 issued within 6 months | ❌ false: request a new CR12 |
| Common | ODPC registration | ❓ unknown: please answer |

**B. What's different in this tender**, compared with the standard checklist, each with its citation:

| Difference | Meaning | Example |
|---|---|---|
| 🆕 **New** | Asked for here but **not** in the standard checklist for this method | *"ISO 27001 certificate required [TD-2 p. 14, MR7]"* |
| ➖ **Not required** | In the standard checklist but **not** asked for in this tender, so don't prepare it | *"No tender security required (usually KES 100,000 for RFQs)"* |
| 🔁 **Changed** | Asked for, but with a different threshold or form than usual | *"CR12 within **3** months (usually 6) [TD-1 p. 4]"*; *"Bid security KES 500,000 (usual: 100,000)"* |

**C. Your answers for this tender.** Every 🆕 New item gets a true/false question (Telegram buttons, or a reply to the email using the item number). The answer is saved to the Compliance Register, so the next tender that asks for the same thing is already answered.

**Verdict link:** the verdict (§11.2) is calculated from these answers. A Core mandatory item marked ❌ false is a COMPLIANCE gap; ❓ unknown on a mandatory item makes the tender NEEDS REVIEW until it is answered.

**Data:**

```sql
CREATE TABLE method_checklist_item (
  method text, version int, item_key text REFERENCES compliance_item(key),
  stage text, level text, tier text CHECK (tier IN ('CORE','COMMON')),
  standard_wording text, usual_threshold jsonb, frequency_count int, sample_size int,
  example_citation_ids bigint[],
  PRIMARY KEY (method, version, item_key)
);
CREATE TABLE tender_checklist_diff (
  tender_id bigint REFERENCES tender(id) ON DELETE CASCADE,
  item_key text, diff_type text CHECK (diff_type IN ('NEW','NOT_REQUIRED','CHANGED')),
  detail text, citation_id bigint REFERENCES citation(id),
  checklist_version int,
  PRIMARY KEY (tender_id, item_key, diff_type)
);
```

### 15.11 Buyer Map and Registration Plan (before go-live)

**Purpose:** before 1 January, tell the organisation **which procuring entities buy software, how they buy it, which require suppliers to register first, what registration costs, and where registering pays off**. Then the team can invest in registration fees with confidence, starting with the bodies that matter most.

**Built during training (December)** from every software tender since 1 July 2025 (§8.3), the light history, and **website checks run in December** (§9.6).

**For each procuring entity:**

| Field | Content |
|---|---|
| Type | Ministry/State Department · County · State corporation/regulator · University/hospital · Donor-funded projects |
| Software tenders since 1 July 2025 | Count **by method**: open, EOI → RFP, RFP, **RFQ**, **restricted**, **framework**, two-stage, single-source notices |
| Typical values | Range and median of awarded values (where published) |
| Submission | Usual channel (e-GP / physical / email) from the Submission Methods Report |
| **Registration needed first?** | **Yes** if it issued RFQs or restricted tenders (invitation-only, §11.7), or published a supplier-registration/prequalification call (§9.5), or its website says so; otherwise **No (open tenders only)** |
| **Registration details** | Open now? deadline; ICT/software category and code; requirements; **fees** (amount, refundable or not, how to pay); validity period; how to apply; each with **source link and date read** (§9.6). *"No fee stated"* when the site says nothing |
| Our status | Registration tracker (§9.5): not registered / applied / registered (valid to) |
| **Worth registering** | Ranking score (below), with a short reason |

**Worth-registering ranking** (weights in `settings.yaml`):

```
opportunity = (invitation-only software tenders in the last 12 months × typical value)
            + 0.3 × (open software tenders × typical value)        # registration can still help: profile, notices
cost        = registration fee (KES) + preparation effort (configurable, KES equivalent)
rank by opportunity ÷ max(cost, 1); flag "Register now" if registration is open now and rank is in the top 20
```

*Example row (illustrative):* *"Agriculture and Food Authority: 4 software RFQs + 1 open tender since Jul 2025; typical KES 1–2.5M; registration needed first (RFQs); registration ongoing via website form; fee not stated; not registered → **Register now**."*

**Outputs:**

- `Buyer_Map_and_Registration_Plan.xlsx`: all entities, sortable, with the ranking.
- An email to management with the **top 20 to register with**, the total fees for those 20 (where stated), and deadlines of open registration calls.
- **v1 on 18 Dec** (from the tenders learned by then), **v2 on 30 Dec** (all), then refreshed **monthly**.
- The **RFQ Target List** (§15.9) is the RFQ-only view of the same data.

**December website checks:** during training, the bot runs the website check (§9.6) for the **top 50 entities** by opportunity, at night and within the same limits (30 pages per site, polite pacing, read-only). Claude is used for these, as training work.

---

## 16. Security, Privacy and Access Control

| Area | Requirement |
|---|---|
| Secrets | All keys (LLM, WhatsApp token and app secret, Telegram token, GitHub App key, DB, S3) in a secret manager (Doppler, Vault, or cloud secret manager). Never in Git or images. Rotate every 90 days. |
| GitHub | GitHub App, read-only, selected repositories only. No personal access tokens. |
| Network | Only ports 443 (reverse proxy) open. Database, Redis and MinIO on a private network. SSH by key only, from an allow-list. |
| Encryption | TLS everywhere. Object storage server-side encryption. Compliance Register, staff profiles and registration tracker encrypted at application level (AES-256-GCM, key in secret manager). |
| Private organisation data | The bot stores **no** company certificates, staff CVs or ID documents (§12.3). Status values are never committed to Git: `compliance_status.yaml` and any export are in `.gitignore`, and CI secret-scanning blocks them. `project.yaml` files in GitHub hold **no** client contact details or certificates, only true/false flags (§12.1). |
| Access | Dashboard login via organisation SSO (Google Workspace / Microsoft Entra). Roles per §2.3. |
| LLM data handling | Send tender documents (public) freely. Send only Compliance Register **status values** and pseudonymous staff profiles; there are no private documents to send. Testing on a subscription: switch off model-training use of chats (or use a Team/Enterprise seat). Production: organisation API account under commercial terms. |
| Untrusted files | Tender documents are untrusted. Parse them in a separate, non-privileged worker container with no access to secrets. Never run macros or embedded scripts. Scan with ClamAV. |
| Prompt-injection defence | Text inside tender documents is data. Prompts state this. Claude has **no tools** in the bot: in API mode output is limited to the JSON schema; in subscription mode the CLI runs with built-in tools disabled in an empty working directory (§5.4). Nothing Claude returns can send messages, browse or run code. |
| Audit | Every crawl, download, extraction, decision and message is written to `audit_log` (retain 2 years). |
| Backups | Daily PostgreSQL dump + object-storage versioning; retention 30 days; restore tested before go-live. |
| Data retention | Tender documents: 5 years. HAR/run debug files: 14 days. Competitor data: business names and prices only. |

### 16.1 Ownership and continuity

The Telegram bot is private to its owner, but the system belongs to the **organisation**. It must not depend on one person's phone or accounts.

| Asset | Registered to | Backup / transfer |
|---|---|---|
| Telegram bot | Created by the owner; **ownership transferable** in @BotFather | A named backup owner; transfer steps in the runbook |
| Bot token, all secrets | Organisation secret manager | At least 2 admins can read and rotate |
| Email mailbox (`tenders@<org-domain>`) | Organisation Google Workspace / Microsoft 365 | Admin-managed, not a personal mailbox |
| Claude access | Testing: subscription token (personal or Team seat). Production: **organisation Claude Console account** | Production key owned by the organisation; billing to company card |
| GitHub App | Organisation GitHub account | Org owners can manage or revoke |
| Server, domain, storage | Organisation cloud account | Two admins |
| WhatsApp (later) | Organisation Meta Business account | Business admins |
| Code repository | Organisation GitHub | CI deploy keys, not personal tokens |

**Handover pack** (kept in `docs/handover.md`, reviewed quarterly): architecture summary, runbook, list of accounts and owners, how to transfer the bot, how to rotate every secret, how to restore from backup, how to switch the Telegram owner ID, and the contact for each external service.

**If the owner leaves or is unavailable:** the backup owner takes over the bot (BotFather transfer), `TELEGRAM_OWNER_USER_ID` is changed, and the Telegram history stays in the bot chat. All files are also in object storage and email, so nothing is lost.

---

## 17. Observability and Operations

### 17.1 Metrics (Prometheus)

`crawl_pages_total{portal}`, `crawl_errors_total{portal,type}`, `crawl_run_duration_seconds`, `tenders_new_total{portal}`, `software_tenders_new_total`, `docs_downloaded_total`, `ocr_pages_total`, `extraction_failures_total`, `llm_tokens_total{stage}`, `llm_cost_usd_total`, `notifications_sent_total{channel,status}`, `queue_depth{queue}`.

### 17.2 System alerts (to the owner in the private bot, and to the System Admin by email)

| Alert | Condition |
|---|---|
| Portal halted | Run ended `HALTED` (block, CAPTCHA, login wall) |
| Schema drift | Captured JSON is missing expected fields |
| Zero new tenders | A portal reports no new tenders after a working day (possible silent failure) |
| Run missed | No successful run for a portal in 26 hours (catch-up rules in §8.5) |
| Extraction failure rate | More than 10% of documents in a day |
| Notification failures | Any alert send fails twice on any channel |
| LLM budget | Daily cost above configured limit (API mode) |
| LLM usage limit | Subscription usage limit reached: tasks waiting, expected resume time; then a **Resumed** message when work restarts automatically (§5.4.1) |
| Telegram topics | Nightly self-test of private-chat topics failed; fallback group in use (§14.6) |

### 17.3 Runbook (minimum, in `docs/runbook.md`)

How to: re-run a portal; re-process one tender; regenerate a pack; rotate secrets; respond to "portal halted"; update selectors after a portal redesign; restore from backup; switch `LLM_AUTH_MODE`; renew or revoke the Claude subscription token; transfer the Telegram bot to the backup owner; update the Compliance Register and staff profiles.

### 17.4 Missed-tender audit (monthly)

There must be a regular check that the bot is **finding every software tender**, not just processing correctly what it finds.

- **Monthly**, the owner or Bid Manager searches **both portals by hand** for software tenders published in one chosen week (search terms from Appendix C plus their own) and records them with `/audit add <portal> <tender ref>`.
- The bot compares this list with what it found that week and reports: **found / missed / found but classified as not software / excluded by category gate**.
- Every miss gets a reason (keyword missing, wrong category, classifier error, crawl failure). The fix is applied (keywords, classifier examples, category rule) and **the missed tender is processed immediately** if still open.
- The **miss rate** goes into the monthly management report. Target: **0 missed open software tenders**; anything missed in two consecutive audits is escalated to the developers.
- From R3, the bot also runs an automatic cross-check: a broad keyword search over all categories, compared with the classified set, to list *"possible misses"* for the owner to review.

### 17.5 Monthly management report

On the **first working day of each month**, management receives a one-page report (email + PDF) showing whether the bot is paying off:

| Section | Content |
|---|---|
| Pipeline | Software tenders found (by method and portal), eligible, pursued, submitted |
| Results | Bids won / lost / pending; **value won (KES)**; win rate by method and buyer type |
| Effort | Estimated hours saved (tenders analysed × average manual reading time, configurable); drafts produced |
| Readiness | Compliance Register: items false or expiring; checklist items unanswered; registrations held / pending / expiring |
| Quality | Missed-tender audit result (§17.4); citation accuracy from corrections (§15.7); estimated vs actual technical scores where known |
| Costs | Claude API spend vs budget (§18.4); server and storage |
| Next month | Top upcoming tenders by score; registration calls expected |

---

## 18. Deployment and Infrastructure

### 18.1 Go-live hosting (single VM)

- 1 VM: **8 vCPU, 16 GB RAM, 200 GB SSD**, Ubuntu 24.04 LTS, ideally hosted in or near Kenya for latency to the portals.
- Docker Compose services: `api`, `worker-crawl` (Playwright image, concurrency 1 per portal), `worker-process` (parsing/OCR, concurrency 2), `worker-llm` (concurrency 4), `beat`, `postgres`, `redis`, `minio`, `caddy` (TLS reverse proxy), `prometheus`, `grafana`.
- Playwright image: `mcr.microsoft.com/playwright/python:<pinned-version>-noble`, with Chromium only.
- LLM worker image: Python + Anthropic SDK; in subscription mode it also contains the Claude Code CLI (pinned version), run as a non-root user with no network access except Anthropic's endpoints.
- Separate **staging** stack with its own Telegram test bot, test mailbox and (later) WhatsApp test number.

### 18.2 CI/CD

- GitHub Actions: lint (ruff), types (mypy), unit tests, adapter contract tests against recorded fixtures, build images, push to registry, deploy to staging on merge to `main`, manual approval to production.
- Database changes with Django migrations. Each migration is reversible.

### 18.3 Configuration (see Appendix B for variables)

`config/settings.yaml` holds keyword lists, schedules, thresholds, fit-score weights, value sweet-spot, recipients and roles. It can be changed without code changes and is audited.

### 18.4 Running cost estimate

Exact prices depend on the hosting provider and on Claude's current price list, so the figures below are **a method plus placeholders**. They are filled in from quotes and from token usage measured during testing.

**One-off costs (December 2026)**

| Item | Basis | Estimate |
|---|---|---|
| Development | 2 developers × 3.5 weeks + tech lead part-time | Internal |
| Training (Claude) | All software tenders since 1 July 2025 (count from the census) × 4–6 calls; on the subscription if it finishes in time, otherwise API + Batch API | Subscription fee, or API cost measured from the census count |
| Certificates and accreditations (ICTA, ODPC, ISO, etc.) | From Compliance Catalogue | Separate budget line, not part of the bot |

**Monthly costs (from January 2027)**

| Item | Basis | How to estimate |
|---|---|---|
| Server (8 vCPU, 16 GB, 200 GB SSD) | One VM | Provider quote |
| Object storage + backups | About 5–20 GB/month of tender documents (grows with history) | Provider price × GB |
| Claude API | From January (production): see the estimate below | About **USD 25–65 a month** for 30–100 tenders; **budget USD 150/month** with margin |
| Email | Existing organisation mailbox | Usually no extra cost |
| Telegram | Free | 0 |
| WhatsApp (later) | Meta charges per template message by category and country | Meta price list × alerts per month |
| Domain/TLS | Caddy + Let's Encrypt | Domain only |
| Monitoring (Sentry free tier, self-hosted Grafana) | | Usually 0 |

#### 18.4.1 Claude API cost estimate (for go-live and production)

During December the bot runs on the Claude **subscription** (§5.4). The organisation should still plan for the **API**, which is used from January (or earlier if training needs it, §8.3.2). The estimate below uses Anthropic's **published API prices, checked on 9 Dec 2026**:

| Model (used for) | Input | Output | Cache hit | Batch (50% off) |
|---|---|---|---|---|
| Claude Haiku 5.5 (classification), prompts ≤ 100k tokens | $0.10 / M tokens | $0.50 / M | $0.01 / M | $0.05 in / $0.25 out |
| Claude Sonnet 5.5 (extraction, matching, scoring, Q&A, website checks) | $2 / M | $10 / M | $0.10 / M | $1 in / $5 out |
| Claude Opus 5.5 (drafts, letters) | $4 / M | $20 / M | $0.20 / M | $2 in / $10 out |

*(M = million tokens. Prompt caching: 5-minute cache writes cost 1.25× input; cache hits on Sonnet/Opus 5.5 cost 0.05× input. Prices change; check the Claude pricing page before budgeting.)*

**Assumptions per tender** (typical 100-page tender ≈ 80,000 tokens; relevant sections ≈ 45,000 tokens):

| Step | Model | Tokens (approx.) |
|---|---|---|
| Classify from notice | Haiku | 4k in / 0.3k out |
| Extraction pass (sections written to cache) | Sonnet | 45k cached write / 7k out |
| Missed-items pass, method + submission details (reading from cache) | Sonnet | 2 × (45k cache hit + 3k in) / 4k out |
| Matching, gaps, checklist differences, estimated score | Sonnet | 22k in / 5.5k out |
| Draft and letters (only when a draft is made) | Opus | 35k in / 14k out |

**Estimated cost per tender:**

| Case | Cost (USD) |
|---|---|
| Typical tender **with** draft | ≈ **0.76** |
| Large tender (≈ 200 pages) with draft | ≈ 1.12 |
| Tender **without** draft (not eligible, RFQ not registered, training) | ≈ 0.34 |
| Training, per tender, with the Batch API | ≈ 0.17 |
| Non-software tender (classification only) | ≈ 0.0006 |
| Website check (one entity, about 30 pages) | ≈ 0.14 |
| One `/ask` question | ≈ 0.04 |

**What to expect:**

| Scenario | Estimate (USD) |
|---|---|
| **Training** (one-off) on the API: 100 / 200 / 300 tenders | **17 / 34 / 51** with Batch API (34 / 69 / 103 without) |
| **Go-live night** (about 100 open tenders, 60% with drafts) | ≈ **60** (one-off) |
| **Monthly**: 30 software tenders | ≈ 22 |
| **Monthly**: 60 software tenders | ≈ 40 |
| **Monthly**: 100 software tenders | ≈ 64 |

*Monthly figures include classification of non-software tenders, about 10 website checks and 60 questions.*

**Claude-light effect:** the figures above are for **full** mode. In light mode (§5.4.2) most per-tender analysis runs without Claude, so the monthly figures are expected to be **roughly 70–90% lower**, mainly drafts and questions. Keep the recommended budget below as a ceiling until January's real usage is known.

**Recommended budget:**

- **Before go-live:** load **USD 200** of API credit in the organisation's Claude Console account. That covers training on the API if needed, the go-live night and January, with margin.
- **Monthly cap:** set a Console spend limit of **USD 150/month** and `LLM_DAILY_BUDGET_USD = 15` for normal nights. Raise the daily limit to **USD 100** for the go-live night and for any day of API training, then set it back. This allows about 2× the expected usage for re-processing after addenda, corrections and re-extraction.
- After January, set the budget from the **real figures** in the monthly report (§17.5). The census count (§8.3.1) tells you early which monthly row applies.

These are **estimates**: real token counts depend on document length and scanned pages. The `llm_tokens_total` and `llm_cost_usd_total` metrics (§17.1) measure actual spend from the first night.

**Cost controls:** `LLM_DAILY_BUDGET_USD` hard stop with Telegram alert; classify with the smallest model before reading full documents; prompt caching for repeated passes over the same document; Batch API if training is re-run at larger scale; skip drafting for NOT_ELIGIBLE (§11.4).

The pilot (21–30 Dec) measures real token usage. The estimate above is updated with it and sent to management with the Compliance Catalogue v2 on 30 Dec.

---

## 19. Testing and Acceptance Criteria

### 19.1 Test types

| Type | What |
|---|---|
| Unit | Normalisers, de-duplication, verdict rules, estimated score and fit score, template rendering |
| Adapter contract tests | Recorded JSON/HTML fixtures from both portals. Validate the parsers. Fail clearly when the shape changes. |
| Live smoke test (staging, daily) | Open each portal, read page 1 of the active list, open one notice. No downloads. |
| Extraction evaluation | The **30-tender verified sample** (§8.3.3), verified by the Bid Manager. Measure per-stage precision/recall. Grows with corrected tenders after go-live (§15.7) |
| Classifier evaluation | Labelled set from §9.4 |
| End-to-end | From a recorded tender, generate the pack and send it to staging Telegram and email (and WhatsApp when enabled) |
| Security | Secret scanning, dependency audit, check that a malicious PDF/zip is contained |

### 19.2 Acceptance criteria for go-live (1 Jan 2027)

| # | Criterion | Target |
|---|---|---|
| A1 | Both portals crawled successfully on 5 consecutive nights in staging | 100% of scheduled runs |
| A2 | Software classifier recall / precision | ≥ 95% / ≥ 80% |
| A3 | Closing date captured correctly | 100% on test set |
| A4 | All listed documents downloaded for software tenders | ≥ 98% |
| A5 | Mandatory requirement extraction recall | ≥ 80%, every item with page reference (90% until 16 Dec 2026) |
| A6 | Eligibility verdict agrees with bid manager review | ≥ 85% on 20 live tenders |
| A7 | Alerts with attachment delivered on Telegram and email (WhatsApp if approved by then) | Yes |
| A8 | Telegram commands working; bot answers only the owner | All commands in §14.3 |
| A9 | Historical readiness (§15.6) | All targets met |
| A10 | Tenders published by 23:59 are notified by the end of the following night's run | 100% |
| A11 | Audit log complete for a sample of 10 tenders | Yes |
| A12 | Backup restore tested | Yes |
| A13 | Citation coverage: every requirement and every number in the draft has a source | 100% |
| A14 | Citation accuracy on a manual spot-check of 50 citations (right document, page and clause) | ≥ 98% |
| A15 | Pipeline completes end-to-end with GitHub **disconnected** | Yes, with placeholders and no errors |
| A16 | Per-tender email contains link, all notice fields, all portal documents (verified against portal list) and draft; one email per tender, sent when that tender finishes | 100% on 10 test tenders |
| A17 | Each tender has its own topic **in the owner's private bot chat** with all documents, draft and updates; messages from any other Telegram user are ignored | R2: 100% on 10 test tenders (the owner-only rule is tested in R1 by A8) |
| A18 | Deadline Board email is sent after the last per-tender email of the run, lists every open tender, sorted earliest closing first, and includes the .xlsx and .ics attachments | Yes, on 5 consecutive staging nights |
| A19 | Simulated failure of one portal at 00:00 is recovered by a catch-up run; no tender published in the gap is missed | Yes |
| A20 | Every draft has a submission checklist matching the tender's method (e-GP forms/envelopes or physical venue/copies/labels), with citations | 100% on 10 test tenders |
| A21 | Lots detected and assessed separately; EOI→RFP and re-advertised links found on a test set | ≥ 90% |
| A22 | Same results (within tolerance) in `subscription` and `api_key` modes on the extraction evaluation set | Yes |
| A23 | No company certificates, staff names or CVs are stored anywhere in the bot, its storage or Git; compliance status files are blocked from commits | Verified by scan of database, storage and repository |
| A24 | `/ask` answers cite their sources, and say "not stated in the documents" when the answer isn't there | 20 test questions |
| A25 | Every RFQ is labelled invitation-only with our registration status with that entity | 100% on test set |
| A26 | Supplier-registration calls with an ICT/software category are detected in any category and alerted as HIGH PRIORITY | 100% on 5 test calls; no non-ICT calls alerted |
| A27 | RFQ Target List v1 produced from all learned RFQs and registration calls, with ranking and registration status | Delivered 18 Dec |
| A28 | Website check on 10 entities: official domain correct (or owner asked), registration info and fees reported **only** with a source link, "No fee stated" when absent | 10 of 10; zero unsourced fee claims |
| A29 | Website check never submits forms, logs in or exceeds the page limit | Verified from crawl logs |
| A30 | Undecided ELIGIBLE tenders become "Watch (auto)" and get reminders; a person's decision replaces it and is never overwritten | 100% on test set |
| A31 | Method identified and labelled correctly on a test set covering at least 8 methods; EOI drafts, stage-1 drafts and single-source response letters produced where applicable; ACT NOW shown for single-source intents | ≥ 95% correct labels |
| A32 | Training Census counts every software tender since 1 July 2025 (checked by hand against both portals for one month); every counted tender ends DONE, FAILED with reason, or EXCLUDED | 100% accounted for |
| A33 | Every tender email has a "How to submit" box (channel, deadline, venue or e-GP steps, copies, labelling) with citations | 100% on 10 test tenders |
| A34 | Each tender shows its method checklist with true/false answers, and correctly lists New / Not required / Changed items with citations; answers to New items are saved for later tenders | 100% on 10 test tenders across 4 methods |
| A35 | Estimated score computed from the tender's own scoring table with citations for every criterion; certain vs assumed points shown; "Best chances" table sorted by score | 10 test tenders; points per objective criterion match a manual calculation |
| A36 | First night: emails only for tenders scoring ≥ 70 (mandatory PASS) or closing within 7 days; all others archived and on the board; normal mode from night 2 | Yes |
| A37 | Addendum on a SUBMITTED tender produces a ⚠ CHANGED AFTER SUBMISSION alert showing what changed | Yes |
| A38 | Holiday/weekend warning shown when closing or clarification deadline falls on or right after one | 100% on test dates |
| A39 | Donor-funded tenders labelled with the donor and get the donor checklist | 100% on 5 test tenders |
| A40 | Drafts use approved library sections where they fit and cite the library version | R2 |
| A41 | Simulated usage limit in the middle of a 20-tender run: tasks marked WAITING_LIMIT, owner told the resume time, work **resumes automatically** after the reset from the interrupted task; no task repeated, no duplicate email, nothing lost. Same after a worker crash | Yes |
| A42 | Every Claude call is a fresh session (no `--continue`/`--resume`, new empty temp directory, no prior conversation); task inputs contain only the chunks needed | Verified from task logs on a full night |
| A43 | Light mode: mandatory recall ≥ 80% and Claude tokens per tender ≥ 70% lower than full mode on the evaluation set | Yes |
| A44 | With Claude off (or paused), every tender email is still sent as "Partial analysis" listing what wasn't checked; an UPDATED email follows when Claude returns | Yes |
| A45 | Buyer Map v1 delivered 18 Dec: all entities with software tenders since 1 July 2025, methods, registration-needed flag, fees with sources (or "No fee stated"), ranking; website checks done for the top 50 | Yes |

### 19.4 Development method: test-driven, one FR at a time

The system is built **test-first (TDD)**, one **functional requirement (FR)** at a time, from the register in **Appendix J**.

- **76 FRs**: 53 in Release 1, 15 in Release 2, 8 in Release 3. Each has a blueprint reference, dependencies, a go-live check (where one applies), **tests to write first** and a **definition of done**. That is **840 checklist items** in total.
- **Red → Green → Refactor** for every FR: write the FR's tests and see them fail; write the minimum code to pass; clean up with tests still green.
- **An FR is complete only when every item in its checklist is ticked.** Then it is **committed locally** and the developer moves to the next FR.
- **Progress** is the share of ticked checklist items across the whole project, shown overall, per release and per FR by `tools/progress.py` (Appendix J.4).

The full rules are in Appendix J.

---

## 20. Delivery Plan to 1 January 2027

The time available is about **3.5 weeks**, including the holiday period. The plan below starts the training crawl and light-history load **in week 1**. Both run at night at polite crawl speed.

| Week | Dates | Deliverables | Owner |
|---|---|---|---|
| **0** | Tue 8 – Fri 11 Dec | Approve this blueprint; read and file portal T&Cs (R6); create GitHub App; create Telegram bot and tenders mailbox; **start Meta business verification for WhatsApp** (optional channel); set up VM, Docker, CI; agree `portfolio/` convention and start filling `project.yaml` (including `features`) for past projects; **management reviews Appendix G and starts applying for missing certificates now** | Tech lead, Admin, Compliance Officer |
| **1** | Mon 14 – Fri 18 Dec | PPIP adapter (active, documents, contracts, OCDS loader); e-GP adapter (active list, notice, downloads); database schema and migrations; object storage; **start training crawl: candidate pool → owner approves 20 → deep extraction; light-history load** (OCDS load + e-GP Closed/Opened) | Developer 1 |
| | | Document processor (text, OCR, chunking, embeddings); classifier (rules + LLM); labelled set started; requirement extractor v1 | Developer 2 |
| | **Mon 14 – Fri 18 Dec** | Training Census (by 15 Dec); learning one by one, newest first; Bid Manager checks the 30-tender sample; **Compliance Catalogue v1, RFQ Target List v1 and Submission Methods Report v1** emailed to management on Fri 18 Dec (based on tenders learned by then) | Developer 2 + Bid Manager |
| **2** | Mon 21 – Wed 24 Dec | Extraction validation; Compliance Register and staff profiles filled in (status only); portfolio indexer + capability inventory; eligibility engine + gap classification (Compliance/Buildable/Hard); read-once ledger | Dev 1 + Dev 2; Compliance Officer fills vault |
| | **Mon 21 – Wed 30 Dec** | **Pilot:** nightly 00:00 runs on staging with whatever stages are ready (discovery and downloads from 21 Dec; full pipeline from 28 Dec), notifications to the owner only; measure tokens and costs; fix issues through the corrections loop | All |
| | Thu 25 – Fri 26 Dec | Public holidays: pilot nightly runs continue unattended; monitoring on | — |
| **3** | Mon 28 – Wed 30 Dec | Bid-pack generator with citations, submission checklist, clarification letters; per-tender emails, Telegram alerts, Deadline Board; reminders; end-to-end tests; **acceptance tests A1–A24** in staging; **Compliance Catalogue v2 + cost estimate** (30 Dec) | Both developers, Bid Manager reviews packs |
| **Go-live** | Thu 31 Dec | Production deploy, smoke test; private Telegram bot and mailbox live; **first scheduled run 00:00 on Fri 1 Jan 2027** | Tech lead |
| **Hypercare + R2** | 1 – 15 Jan 2027 | Daily review of alerts with the Bid Manager; tune keywords and thresholds; fix drift; **build and release R2** (§20.1) | All |
| **R3** | 16 Jan – 28 Feb 2027 | Build and release R3 (§20.1) | Developers |

**Minimum team:** 2 Python developers full-time + tech lead (part-time) + bot owner (approvals, pilot review) + Compliance Officer (fill in the Compliance Register and staff profiles, about half a day) + Bid Manager (sample verification about 7–8 hours on 16–18 Dec, then about 1 hour a day in week 3).

### 20.1 Three releases

The scope has grown well beyond what two developers can build and test properly in three weeks. Delivery is therefore split into **three releases**. The weekly plan above builds **Release 1**; Releases 2 and 3 follow in January and February.

| Release | Date | Contents | Why this order |
|---|---|---|---|
| **R1: Go-live** | **1 Jan 2027** | Both portal adapters; category gate; read-once ledger and missed-run recovery; downloads and tender bundle; e-GP pack reader; facts with sources and conflicts; evaluation structure; requirement extraction with citations; work-type triage; golden fixtures; method labels (§9.7); Method Checklists with true/false answers (§15.10); **Estimated Score** and "Best chances" (§11.9); verdicts and gap types; per-tender emails with "How to submit"; private Telegram bot with alerts and commands; Deadline Board; closing reminders; first-night mode (§8.7); Compliance Register; training census + learning + Compliance Catalogue; **website checks + Buyer Map and Registration Plan (§9.6, §15.11)**; **knowledge-first Claude-light pipeline with no-Claude fallback (§5.4.2)**; audit log | Tells the team **which tenders to apply for, what each needs, and where to register** from day one |
| **R2: Mid-January** | by 15 Jan 2027 | **Telegram topics and the dashboard** (moved from R1); draft bid packs with screenshots and capability matching (§13, §12.1–12.2); approved content library (§13.9); RFQ invitation-only handling + registration calls (§9.5, §11.7); event reminders (§14.8); tender Q&A (§14.6); EOI / stage-1 / single-source outputs (§9.7); donor-funded rules (§9.7.4); document fees in emails (§13.7) | Raises draft quality and widens the pipeline once the core is stable |
| **R3: February** | by 28 Feb 2027 | Clarification letters (§13.8); staff-capacity clashes (§11.6); corrections loop and outcome learning (§15.7, §15.8); score calibration from results (§11.9.3); monthly management report (§17.5); missed-tender audit automation (§17.4); WhatsApp if chosen; then Phase 2 (§23) | Depends on real usage data from January |

**Never cut from R1:** both portals, closing dates, document download, mandatory extraction with citations, method label, checklist and estimated score, read-once ledger, per-tender email, Deadline Board, audit log.

**If R1 slips:** Telegram topics and the dashboard have already moved to R2 (15 December 2026). No further cut has been agreed. The build order and the remaining options are in `docs/RELEASE-1-BUILD-PLAN.md`.

The **training outputs** (Census, Compliance Catalogue, Method Checklists, Submission Methods Report, RFQ Target List) are produced in December regardless of release, because the organisation needs them to prepare certificates and registrations.

---

## 21. Risks and Mitigations

| # | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| 1 | Portal terms restrict automated access | High | **Happened for e-GP** (clause 2.4, §3.1.1) | e-GP: manual intake by a person, letter to the National Treasury asking for permission or a data feed; PPIP: letter to PPRA asking for confirmation; R6 legal check before go-live; polite crawling; stop on block; option to ask PPRA / National Treasury for official data access (PPIP already publishes OCDS) |
| 2 | Portal UI or API changes | High | Medium | Network-capture approach, contract tests, drift alerts, DOM fallback, runbook |
| 3 | WhatsApp approval delayed | Low | Medium | Go live on Telegram + email; WhatsApp switched on by config later if chosen (D6) |
| 4 | Scanned/low-quality tender PDFs | Medium | High | OCR, confidence scores, NEEDS_REVIEW queue |
| 5 | Wrong "eligible" verdict leads to a failed bid | High | Medium | Human review is mandatory; source references for every item; verdict wording; outcome feedback loop |
| 6 | Missing or outdated portfolio evidence | High | High | `project.yaml` convention and manual portfolio filled in weeks 0–2; warnings for invalid or missing files; GitHub optional (§12.0) |
| 7 | Expired compliance documents | High | Medium | Compliance Register expiry alerts; monthly prompt where no date is recorded; verdict checks valid-until against closing date |
| 8 | LLM cost overrun (production) | Low | Medium | Classify with the smallest model first; extract only software tenders; Batch API and prompt caching in API mode; daily budget limit and alert |
| 9 | Timeline (holidays) | High | High | Training crawl from week 1; cut-line agreed in advance; hypercare in January |
| 10 | Leakage of confidential client screenshots or staff data | High | Low | `confidential` flag; emails only to configured internal recipients; Telegram owner-only; staff consent; no public links |
| 11 | e-GP documents only for logged-in suppliers on some tenders | Medium | Medium | Record as "Documents require e-GP login"; alert team to download manually; never use credentials in bot |
| 12 | Software tenders filed under **Goods** are missed, or too many irrelevant Goods tenders get through | Medium | Medium | Goods notices are checked by wording before download (§9.0); every drop is logged, so the missed-tender audit can find mistakes; count Goods on the live list in the first week |
| 13 | Some certificates have long lead times (e.g. ICTA accreditation, ISO 27001) and cannot be obtained by 1 Jan | High | High | Start applications now from Appendix G; the bot marks tenders needing them as NOT_ELIGIBLE until held, and tracks progress |
| 14 | Buildable-gap estimates are optimistic | Medium | Medium | Tech lead confirms every BUILDABLE gap before Pursue; pack words them as proposed enhancements |
| 15 | Claude subscription usage limits slow the go-live night | Medium | Medium | Training resumes after limits and can switch to the Batch API (§8.3.2); on go-live night, tenders closing soonest go first; queue pauses and resumes; API key for regular production (§5.4) |
| 16 | Subscription token tied to one person | Medium | High (during testing) | Testing only; production key under organisation account (§16.1) |
| 17 | Private-chat topics in Telegram behave inconsistently | Low | Medium | Commands don't depend on topics; owner-only supergroup fallback (§14.6) |
| 18 | Wrong e-GP form names in the checklist | Medium | Low | Names taken from tender documents; unconfirmed names marked "Confirm on e-GP" |
| 19 | Training does not finish by 30 Dec (large census) | Medium | Medium | Newest first, so v1 outputs are current; daily progress; switch to API + Batch API (D11); unfinished tenders continue after go-live |
| 20 | Registered with an entity but still not invited to its RFQs | Medium | Medium | Bot flags each RFQ from entities we're registered with; owner contacts their procurement office; track invitations vs RFQs per entity |
| 21 | Registration calls missed because they are filed in unexpected categories or worded unusually | High | Medium | Registration detection runs on every category (§9.5); keyword list reviewed monthly; entities on the RFQ Target List checked for calls each week |
| 22 | Wrong or fake website taken as an entity's official site | Medium | Low | Domain must come from the entity's own documents or email, or be confirmed by the owner; official suffixes only; aggregators excluded (§9.6) |
| 23 | Entity website out of date (old fees or closed registration shown as open) | Medium | Medium | Every item shows the page link and the date read; owner confirms with the procurement office before paying or applying |
| 24 | An unusual requirement type is missed | Low | Medium | All tenders since 1 July 2025 are learned, not a sample; Appendix G adds known items; every nightly tender extends the catalogue; alert when a new requirement type appears (§15.5) |
| 25 | Team overwhelmed on go-live night | Medium | High | First-night mode (§8.7): emails only for the best-scoring and soonest-closing tenders |
| 26 | Scope too large for the deadline | High | High | Three releases (§20.1); never-cut list for R1 |

---

## 22. Open Decisions

| # | Decision needed | Proposed default | Decide by |
|---|---|---|---|
| D1 | Email recipients and which verdicts each receives | Bid Manager + tech lead: all; contributors: ELIGIBLE / WITH GAPS | 11 Dec |
| D2 | Hosting provider and region | Kenya-hosted or nearby VM; S3-compatible storage | 11 Dec |
| D3 | Which Claude subscription seat for testing | Organisation Team seat if available, otherwise owner's Pro/Max with training use switched off | 11 Dec |
| D4 | Backup owner for the Telegram bot | Named person in IT/engineering | 11 Dec |
| D5 | User-agent contact suffix (R5) | Yes | 11 Dec |
| D6 | WhatsApp: start Meta verification or stay on Telegram + email | Go live on Telegram + email; decide on WhatsApp in January | 11 Dec |
| D7 | Review the Training Census and exclude wrongly counted tenders (§8.3.1) | Learning starts automatically; owner excludes only clear mistakes | 15 Dec |
| D8 | Value sweet-spot for fit score | KES 1M – 50M (to confirm) | 18 Dec |
| D9 | Which past projects may show screenshots externally | Per `confidential` flag in `project.yaml` | 18 Dec |
| D10 | Include consultancy-only tenders (system audits, ICT strategy) | Yes, as sub-type `SYSTEM_AUDIT_CONSULTANCY` | 18 Dec |
| D11 | Claude: whether training needs the API key (large census), monthly budget, date to switch for production | Decide from the census count and progress by 16 Dec; production switch in January | 16 Dec / 30 Dec |
| D12 | Process after a lost bid (window is 14 days under s.167) | Legal adviser confirms how days are counted | 30 Dec |
| D13 | Weekly bid capacity and `max_concurrent_bids` per key person | Bid Manager sets | 30 Dec |
| D14 | Phase 2 scope and order (§23) | Agree at February 2027 review | Feb 2027 |
| D15 | Who applies for supplier registrations and keeps the tracker up to date | Compliance Officer, with owner approval | 18 Dec |
| ~~—~~ | ~~Implementation language~~ | **Decided: Python 3.14 and Django 6.1** (was Python 3.12 with FastAPI) | 15 Dec |

---

## 23. Phase 2 Roadmap

Items 15–17 from the gap review. They are **not** needed for go-live and start after the February 2027 review.

### 23.1 Entity websites and MyGov notices

*Note: since v1.8, entity websites are already checked for **supplier-registration information and fees** (§9.6). Phase 2 extends this to finding **tenders** on entity websites and MyGov.*

**Why:** some tenders, addenda or documents appear on the procuring entity's own website, or are advertised in the government's MyGov newspaper pull-out, before (or without) full details on the portals.

**Design:**

- A curated list of entity tender pages (`config/entity_sources.yaml`): ministries, the 47 counties, and large state corporations that buy software. For each: URL, page type (HTML list or PDF list), and polite crawl schedule (once a day, same R1–R8 rules).
- A generic HTML/PDF list adapter: extract title, reference, closing date and document links. The **same classifier, read-once ledger and de-duplication** (§6.2.4) apply, so a tender seen on both an entity site and PPIP is one tender.
- MyGov: download the weekly issue (where it is published online as PDF), OCR, and split it into notices. Only notices classified as software that pass the category gate (§9.0) go forward.
- Each source has a health check. Sources that break are disabled automatically, and the owner is told.
- **Acceptance:** at least 30 entity sources live; duplicate rate with PPIP/e-GP measured.

### 23.2 Joint-venture partner register

**Why:** hard gaps such as turnover of KES 195M+, 10+ years in business or single contracts above KES 100M (Appendix G) can often only be met with a partner.

**Design:**

- A **partner register** in the dashboard: firm name, contact, capabilities, accreditations (ICTA category/grade, ISO), turnover band, years in business, past joint bids and results, signed NDA (yes/no), and relationship owner.
- When a tender has HARD gaps and **allows joint ventures** (checked from the notice/data sheet), the bot suggests partners whose profile covers the gaps. Example: *"Partner A covers turnover (≥ KES 200M) and ISO 27001; Partner B covers 10+ years."*
- The draft gets a **JV section**: lead partner, the split of responsibilities, and the JV documents the tender asks for (JV agreement, power of attorney, joint and several liability).
- Partner data is business information only and is never shared with other partners.

### 23.3 Competitor watch

**Why:** knowing who bids and who wins similar tenders, and at what prices, sharpens bid/no-bid decisions and pricing.

**Design:** built on data the bot already collects (opening reports and awards, §15):

- **Competitor profiles** (business names only): software tenders bid and won, by entity type and sub-type, typical bid prices relative to the winning price, win rate.
- **Per-tender insight** in the email: *"In the last 12 months, 4 similar county revenue-system tenders were awarded; median award KES 18.5M; the most frequent winner won 2."*
- **Monthly market report** to management: new buyers, average number of bidders, price trends, firms entering or leaving the market.
- Restrictions (§3.2): business names and published prices only; no personal data; internal use only.

---

## 24. Appendices

### Appendix A — Repository structure

```
techbiz-tenderscout/          # repository (organisation GitHub account); started from the K09 Django kit
├── README.md                   # developer guide: setup, TDD workflow, FR completion, tools
├── Makefile                    # make check / quality / live
├── conftest.py                 # FR marker and --fr option
├── pyproject.toml              # Python 3.14, dependencies, ruff/mypy/pytest config
├── requirements*.txt           # lockfiles with hashes (tools/lock.sh)
├── src/
│   ├── manage.py
│   ├── config/                 # Django settings per environment, URLs, Celery app (from the kit)
│   ├── common/                 # settings loader, logging, middleware, errors, storage, security (from the kit)
│   ├── health/                 # /health/live and /health/ready (from the kit)
│   └── tenderscout/
│       ├── db/                 # Django app: all models and migrations
│       ├── audit/              # audit log
│       ├── scheduling/         # schedules, run locks, run records
│       ├── portals/
│       │   ├── base.py             # PortalAdapter protocol, pacing, stop conditions
│       │   ├── ppip/               # adapter, parsers, OCDS loader, fixtures
│       │   └── egp/                # adapter, parsers, fixtures
│       ├── llm/                    # LLMClient protocol; client_subscription.py (Claude Code CLI); client_api.py (Anthropic SDK)
│       ├── classify/               # keyword rules + LLM classifier
│       ├── training/               # census, tagging, one-by-one queue, verification sample, catalogue, submission report
│       ├── documents/              # type detection, conversion, OCR, sectioning
│       ├── extract/                # schemas, prompts, validation, normalisers
│       ├── eligibility/            # matchers, verdict rules, estimated score, fit score, gap types, capacity clashes
│       ├── portfolio/              # GitHub App client, project.yaml schema, indexer
│       ├── compliance/             # Compliance Register, staff profiles, expiry checks
│       ├── packs/                  # docx templates, renderer, citations, bundles, checklists, letters
│       ├── knowledge/              # statistics, award linking, tender links, post-submission tracking
│       ├── notify/                 # email.py, telegram.py, whatsapp.py, board.py, ics.py, templates
│       ├── tasks/              # Celery tasks: crawl, process, llm, notify
│       └── dashboard/          # admin and dashboard pages (R2)
├── templates/
│   ├── bid_pack.docx           # docxtpl template (organisation branding)
│   ├── clarification_letter.docx
│   └── emails/                 # Django HTML templates: tender email, Deadline Board
├── config/
│   ├── environments/           # non-secret settings per environment (from the kit)
│   ├── settings.yaml
│   ├── methods.yaml            # procurement method → label and handling rule (§9.7)
│   └── keywords.yaml
├── tests/
│   ├── fixtures/{ppip,egp}/
│   ├── golden/                 # expected results from the 21 analysed tenders (FR-075)
│   ├── unit/ contract/ e2e/
├── docs/
│   ├── blueprint.md            # this document
│   ├── FR_REGISTER.md          # FR register: source of truth for progress (Appendix J)
│   ├── ACCEPTANCE.md           # result of each go-live check A1–A45
│   ├── adr/                    # recorded decisions
│   ├── runbook.md
│   ├── handover.md
│   └── portal-terms/           # filed copies of T&Cs and robots.txt (R6)
├── docker/
│   ├── Dockerfile.web
│   ├── Dockerfile.crawl        # Playwright base image
│   ├── Dockerfile.llm          # Python + Anthropic SDK (+ Claude Code CLI for subscription mode)
│   └── compose.{dev,staging,prod}.yml   # run with Docker or Podman
├── tools/
│   ├── progress.py             # progress report, start/check/done (Appendix J.5)
│   └── fr_commit.sh            # complete an FR and commit locally
└── .github/workflows/
```

### Appendix B — Environment variables

| Variable | Purpose |
|---|---|
| `APP_ENV` | `staging` / `production` |
| `TZ` | `Africa/Nairobi` |
| `DATABASE_URL` | PostgreSQL |
| `REDIS_URL` | Queue/broker |
| `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` | Object storage |
| `EGP_ENABLED` | `true` (default); `false` switches the e-GP adapter off |
| `HEADLESS` | `false` for e-GP always (condition of e-GP's exception, §3.1.1); `true` allowed for PPIP |
| `CRAWL_MIN_DELAY_S`, `CRAWL_MAX_DELAY_S` | Default 3 and 8 |
| `CRAWL_USER_AGENT_SUFFIX` | R5 |
| `LLM_AUTH_MODE` | `subscription` (testing) or `api_key` (production) |
| `CLAUDE_CODE_OAUTH_TOKEN` | Subscription mode only; created with `claude setup-token` |
| `ANTHROPIC_API_KEY` | API-key mode only; organisation Claude Console account |
| `LLM_MODEL_CLASSIFY`, `LLM_MODEL_EXTRACT`, `LLM_MODEL_DRAFT`, `LLM_MODEL_QA` | e.g. `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`, `claude-sonnet-5-5` |
| `LLM_PRODUCTION_MODE` | `full` during training and pilot; `light` from go-live; `off` = no Claude (§5.4.2) |
| `LLM_MAX_INPUT_TOKENS` | Default 60,000; larger tasks are split (§5.4.1) |
| `LLM_LIMIT_RETRY_MINUTES` | Default 30; used when the reset time isn't reported |
| `LLM_MIN_SECONDS_BETWEEN_TASKS`, `LLM_MAX_TASKS_PER_WINDOW` | Pacing to stay within subscription limits (§5.4.1) |
| `REVIEW_WINDOW_DAYS`, `BID_CAPACITY_POINTS_PER_WEEK` | Post-submission review reminder; capacity clash warnings |
| `LLM_DAILY_BUDGET_USD` | Cost guard |
| `EMBEDDING_MODEL`, `EMBEDDING_DIM` | Local embeddings, e.g. `BAAI/bge-m3`, `1024` |
| `GITHUB_APP_ID`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_INSTALLATION_ID` | Portfolio (only if `GITHUB_ENABLED=true`) |
| `WA_PHONE_NUMBER_ID`, `WA_BUSINESS_ACCOUNT_ID`, `WA_ACCESS_TOKEN`, `WA_APP_SECRET`, `WA_VERIFY_TOKEN` | WhatsApp Cloud API |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `TELEGRAM_OWNER_USER_ID` | Telegram bot, private to one owner |
| `NOTIFY_CHANNELS` | e.g. `telegram,email` (add `whatsapp` when approved) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `ALERT_EMAILS`, `EMAIL_MAX_MB` | Email channel (per-tender emails) |
| `GITHUB_ENABLED` | `true`/`false`; GitHub is optional |
| `TELEGRAM_FALLBACK_GROUP_ID` | Optional: owner-only private supergroup with Topics, used only if private-chat topics fail |
| `DEADLINE_BOARD_CUTOFF` | `06:30`: send the board even if a tender is still processing |
| `MAIN_RUN_CRON` | `0 * * * *`: PPIP every hour (Africa/Nairobi) |
| `EGP_RUN_CRON` | `0 0,8,12,16 * * *`: e-GP four times a day. Empty: e-GP is read in the main run |
| `SEARCH_API_KEY` | Optional web-search API used only to find an entity's official website (§9.6) |
| `ENTITY_SITE_MAX_PAGES`, `ENTITY_SITE_RECHECK_DAYS` | Website check limits: default 30 pages, 7 days |
| `FIRST_NIGHT_MODE`, `FIRST_NIGHT_EMAIL_MIN_SCORE` | `true` for go-live night only; default 70 (§8.7) |
| `LLM_MONTHLY_BUDGET_USD` | Default 150, matching the Console spend limit (§18.4.1) |
| `TRAINING_START_DATE` | `2025-07-01`: earliest publication date for training and history (§8.3.0) |
| `TENDER_CATEGORIES` | `CONSULTANCY_SERVICES,NON_CONSULTANCY_SERVICES,GOODS`; Goods tenders are checked by wording first (§9.0) |
| `DATA_ENCRYPTION_KEY` | Application-level encryption of Compliance Register, staff profiles and tracker |
| `SENTRY_DSN` | Error tracking |
| `SSO_ISSUER`, `SSO_CLIENT_ID`, `SSO_CLIENT_SECRET` | Dashboard login |

### Appendix C — Starter keyword lists (`config/keywords.yaml`)

**Include (case-insensitive, word-boundary):**
software, system, systems, application, app, mobile app, web portal, portal, website, e-service, e-services, digital, digitisation, digitization, automation, automate, ERP, enterprise resource planning, CRM, HMIS, EMR, health information, LMS, learning management, management information system, MIS, database, data centre, cloud, hosting, SaaS, licence, license, subscription, integration, API, interface, platform, dashboard, analytics, business intelligence, BI, data warehouse, AI, artificial intelligence, machine learning, chatbot, GIS, geographic information, revenue collection, revenue management, cashless, payment gateway, e-payment, billing system, queue management, document management, records management, EDMS, e-procurement, e-recruitment, HRMIS, payroll system, attendance system, biometric system, ICT, information technology, cyber security, cybersecurity, penetration testing, vulnerability assessment, system audit, ICT audit, support and maintenance of system, upgrade of system, enhancement of system, customisation, customization, development of, design and development, implementation of

**Registration-call patterns (`registration_call`, checked in every category, §9.5):**
registration of suppliers, registration of contractors, registration of consultants, registration of service providers, supplier registration, prequalification, pre-qualification, list of registered suppliers, registration for the financial year, registration of firms

**Exclude patterns (unless an include term also names software implementation as a main deliverable):**
water supply system, irrigation system, sewerage system, drainage system, solar system, PV system, borehole, public address system (hardware-only), fire suppression system, ventilation system, plumbing, roofing, road, construction of, furniture, stationery, catering, conference facilities, motor vehicle, fuel, uniform, printing, cleaning services, security guards

> These lists are starting points. The owner SHOULD review the "possible software tenders" section of the Deadline Board weekly for the first month and update the lists.

### Appendix D — Example notifications (rendered)

**Per-tender email: subject**

> `[TenderScout] ELIGIBLE WITH GAPS | 84/100 | ORPP/OT/02/2026-2027 | IPPMS upgrade | Closes Thu 17 Dec 2026 11:00`

**Telegram: first post in the tender's topic** (topic name `17 Dec | ORPP/OT/02/2026-2027 | IPPMS upgrade`)

> **ELIGIBLE WITH GAPS · estimated score 84/100 (pass mark 70)**
> Upgrade and enhancement of the Integrated Political Parties Management System
> Office of the Registrar of Political Parties · Consultancy · RFP (QCBS 80/20)
> Closes **Thu 17 Dec 2026, 11:00 EAT** (8 d 23 h) · Submission: e-GP
> Gaps: tender security KES 150,000 [TD-2 p. 9, ITC 20.1]; 1 of 5 similar projects lacks a completion certificate
> 📎 Portal_Documents.zip · Notice.pdf · Draft v1 · Requirements.xlsx
> [✅ Pursue] [⏭ Skip] [👀 Watch] [🔗 Open on portal]

**WhatsApp (only if enabled later): template `tender_eligibility_alert`**

> 📎 *TechBiz_Bid_Draft_ORPP-OT-02-2026-2027_v1.docx*
> New software tender: Upgrade and enhancement of the Integrated Political Parties Management System · Reference: ORPP/OT/02/2026-2027 · Closes: Thu 17 Dec 2026, 11:00 EAT · Assessment: Eligible with gaps · Estimated score: 84/100 · Reply PURSUE, SKIP or DETAILS.

*(The tender is a real active tender seen on PPIP on 8 Dec 2026, used only to illustrate the format. The verdict, score, gaps and page references are made-up example values.)*

### Appendix E — Definitions

| Term | Meaning |
|---|---|
| e-GP | Electronic Government Procurement system of the Government of Kenya (National Treasury) |
| PPIP | Public Procurement Information Portal (PPRA) |
| PPRA | Public Procurement Regulatory Authority |
| PE | Procuring Entity |
| OCDS | Open Contracting Data Standard; PPIP publishes yearly OCDS datasets |
| AGPO | Access to Government Procurement Opportunities (reservations for youth, women, persons with disability) |
| ToR | Terms of Reference |
| QCBS | Quality- and Cost-Based Selection |
| RFQ / RFP / EOI | Request for Quotation / Request for Proposal / Expression of Interest |
| Mandatory (Preliminary) stage | Pass/fail checks on documents and forms; failing any one disqualifies the bid |
| Technical stage | Scored or yes/no evaluation of experience, staff, methodology and specifications |
| Financial stage | Price evaluation; with the technical result this determines the award |
| Draft bid pack | The Word document the bot generates for the bid team to review and complete |

### Appendix F — Reference sources

- e-GP Kenya portal: https://egpkenya.go.ke (Tenders, Contracts, notice pages and opening reports, observed 8 Dec 2026)
- PPIP: https://tenders.go.ke (Tenders, Contracts, OCDS, observed 8 Dec 2026)
- National Treasury / BRS notices on mandatory e-GP supplier registration from 1 July 2025
- WhatsApp Business Platform documentation: service messages, customer-service window, utility templates, document messages (developers.facebook.com)
- Kenya Data Protection Act, 2019 and Data Protection (General) Regulations, 2021 (kenyalaw.org / odpc.go.ke)
- ICT Authority supplier accreditation prerequisites: https://accreditation.icta.go.ke/company-accreditation-prerequisites
- Tender documents read for Appendix G (PPIP, 8 Dec 2026): ORPP/OT/02/2026-2027, KE-ICTA-571747-NC-RFP, CBK/EOI/001/2026-2027
- Claude Code authentication (long-lived token with `claude setup-token`, `CLAUDE_CODE_OAUTH_TOKEN`): https://code.claude.com/docs/en/authentication
- Claude Agent SDK overview (authentication note for products built on the SDK): https://code.claude.com/docs/en/agent-sdk/overview
- Telegram Bot API changelog (topics in private chats, Bot API 9.3–9.4): https://core.telegram.org/bots/api-changelog

### Appendix G — Preliminary Compliance Catalogue (manual, 8 Dec 2026)

**Purpose:** let the organisation start obtaining certificates **now**, before the bot's data-driven catalogue (v1 on 18 Dec, §15.5) is ready.

**Basis:** three real software tenders open on PPIP on 8 Dec 2026, plus general Kenyan public-procurement practice. The **Seen in** column shows which of these tenders asked for the item:

- **ORPP** = ORPP/OT/02/2026-2027: upgrade of the Integrated Political Parties Management System (Consultancy, RFP, QCBS 80/20)
- **ICTA** = KE-ICTA-571747-NC-RFP: enhancement of the Smart Academy Portal (Non-Consultancy, RFP, technical 80 / cost 20, World Bank-financed)
- **CBK** = CBK/EOI/001/2026-2027: ERP Expression of Interest (Non-Consultancy)
- **General** = common in Kenyan tenders but **not** in these three documents. Treat as likely, and the bot will confirm the frequency.

> This is a starting list from a small sample, not a guarantee. Thresholds differ a lot between tenders (compare ORPP's 10 years with ICTA's KES 195M turnover). The bot's catalogue will give real frequencies.

#### G.1 Stage 1 — Mandatory / Preliminary (pass/fail knockout)

**Firm level**

| # | Item | Typical wording / threshold seen | Seen in | Priority |
|---|---|---|---|---|
| M1 | Certificate of Incorporation / Business Registration | Valid certificate | ORPP, ICTA, CBK | Must hold |
| M2 | KRA Tax Compliance Certificate | Valid at least to the opening date; ICTA also asks for an active PIN and **eTIMS registration** | ORPP, ICTA, CBK | Must hold, renew yearly |
| M3 | CR12 | Issued **within 6 months** of closing | ORPP | Request fresh copy per bid |
| M4 | County Single Business Permit | Valid for current year | ORPP | Must hold |
| M5 | Audited financial statements | Last **3 years** (e.g. 2023–2025) | ORPP (mandatory), ICTA (financial) | Must hold |
| M6 | Tender / bid security | ORPP: KES 150,000; ICTA: **KES 3,000,000** bank guarantee from a CBK-licensed bank or PPRA-approved insurer | ORPP, ICTA | Arrange per bid; set up a facility with the bank |
| M7 | **ODPC registration** (data controller/processor) | "Valid ODPC registration under the Data Protection Act 2019" | ICTA | **High** — software tenders handle personal data |
| M8 | Self-declarations: not debarred (SD1), no corrupt practice (SD2), Code of Ethics | Signed forms in tender | ORPP, ICTA | Template, sign per bid |
| M9 | Form of Tender / Letter of Proposal, Confidential Business Questionnaire, Certificate of Independent Proposal Determination | Signed, stamped | ORPP, ICTA | Template per bid |
| M10 | Power of attorney / authorisation of signatory | Proposal signed by holder of power of attorney | ORPP, ICTA | Prepare once, renew as needed |
| M11 | Pagination/serialisation and required format | Every page serialised (PPADA 2015 s.74) | ORPP, CBK | Process rule in bid pack |
| M12 | Bid validity | e.g. 120 days | ORPP | Process rule |
| M13 | Company profile | Current profile | CBK | Keep updated |
| M14 | Beneficial ownership disclosure | Within 8 business days of request | ICTA | Prepare once |
| M15 | e-GP supplier registration | Required to bid on e-GP since 1 Jul 2025 | General | Must hold |
| M16 | **ICT Authority (ICTA) accreditation**: *Systems and Applications* category (and *ICT Consultancy* where relevant), graded ICTA 1–7 | Often asked by government ICT tenders | General (not in these 3) | **High**: long lead time, start now |
| M17 | AGPO certificate | Only for reserved tenders (youth/women/PWD) | General | Only if eligible |
| M18 | Local presence / local support model in Kenya | Local presence or partner with certified staff | CBK | Office address + support model doc |
| M19 | OEM / product partnership evidence | For COTS products such as ERP: authorised partnership | CBK | Only for COTS bids |

**Individual level:** at this stage usually only **Key Experts not appearing in more than one proposal** (ORPP) and **not proposing public officials** (ORPP).

#### G.2 Stage 2 — Technical evaluation (scored; pass mark 75–80 in these tenders)

**Firm level**

| # | Item | Typical wording / threshold seen | Seen in |
|---|---|---|---|
| T1 | General experience in software/system development | ORPP: 10+ years = full marks (5 years = minimum points); ICTA: 5 years | ORPP, ICTA |
| T2 | Similar assignments | ORPP: 5+ similar = full marks; ICTA: one contract ≥ KES 135M or two ≥ KES 84M within 5 years | ORPP, ICTA |
| T3 | Evidence of similar work | Signed contracts, **completion / operational acceptance certificates**, reference letters | ORPP, ICTA |
| T4 | Specialised experience | e.g. government/regulatory systems, registration/identity systems, QR-code document verification, multi-system API integration, mobile field-data apps | ORPP |
| T5 | Methodology and work plan | Inception, requirements, design, migration, testing/UAT, deployment, support | ORPP, ICTA |
| T6 | Architecture, security, data protection | Scalability, HA, OWASP ASVS, WCAG 2.1 AA, DPIA, encryption, DR (RTO/RPO), data residency in Kenya | ORPP, ICTA, CBK |
| T7 | Integrations | eCitizen SSO with MFA, REST APIs, ISO 20022 (finance), e-GP integration | ICTA, CBK |
| T8 | Training, knowledge transfer, documentation | User and admin training, manuals, source code portability | ORPP, ICTA |
| T9 | Risk management and QA plan | | ORPP |
| T10 | **ISO/IEC 27001** compliance | Named for CBK ERP | CBK |
| T11 | Compliance with Computer Misuse and Cybercrimes Act 2018 / sector cyber guidelines | | CBK |
| T12 | Screenshots for specific functional requirements / live demo | Not in these 3 documents, but reported as common for COTS/ERP tenders. The bot will measure how often | General |

**Individual level (key staff): degrees, years, certifications, signed CVs**

| Role | Qualification and experience seen | Seen in |
|---|---|---|
| Project Manager / Team Leader | Bachelor's; 10+ yrs; 5+ yrs managing large software projects; **PMP or PRINCE2** (ICTA: 8+ yrs) | ORPP, ICTA |
| Solution Architect / Team Leader | Bachelor's (ICTA: advanced degree); 8–10+ yrs architecture; architecture certification where applicable | ORPP, ICTA |
| Software Developers (backend/frontend) | Bachelor's; 5–8+ yrs; ORPP prefers C#/.NET, Angular, REST, MS SQL | ORPP, ICTA |
| Mobile App Developer | Degree/diploma; 5+ yrs Android; offline-first apps | ORPP |
| QA / Test Lead | Bachelor's; 5–6+ yrs; performance, security, UAT testing | ORPP, ICTA |
| DevOps / Security Engineer | 6+ yrs; **security certifications** | ICTA |
| Implementation & Support Engineer | 5+ yrs; deployment, virtualisation, backup/DR, CI/CD | ORPP |
| UI/UX (and accessibility) Designer | 3–6+ yrs; government/enterprise UI; accessibility | ORPP, ICTA |
| Data/AI Architect | 6+ yrs | ICTA |
| Business Analyst / Product Lead | 6+ yrs | ICTA |
| Cybersecurity Expert | Listed, no threshold stated | ICTA |

**For every key staff member keep:** certified degree copies, professional certificates, a signed CV in the tender's format, and a signed **availability/commitment letter**. Key experts must be available at negotiation, or the bid can be rejected (ORPP).

#### G.3 Stage 3 — Financial

| # | Item | Seen |
|---|---|---|
| F1 | Method: **QCBS** with technical 80% / financial 20% (financial score = 100 × lowest price / our price) | ORPP, ICTA |
| F2 | Separate, sealed financial proposal; opened only after passing technical stage | ORPP, ICTA |
| F3 | Prices in KES, taxes itemised | ORPP, ICTA |
| F4 | Recurrent costs (support after warranty) discounted to present value and added to price | ICTA |
| F5 | Abnormally low/high prices trigger clarification or rejection | ORPP, ICTA |
| F6 | Financial capacity: average annual turnover (ICTA: ≥ KES 195M over 3 yrs) and access to funds (ICTA: ≥ KES 32.5M) | ICTA, CBK (no figure) |

#### G.4 Stage 4 — Post-qualification and award

| # | Item | Seen |
|---|---|---|
| A1 | Due diligence: verification of documents, PPRA debarment check, client calls/site visits | ORPP, ICTA |
| A2 | Key-expert availability confirmed before negotiations | ORPP |
| A3 | Negotiations, notification of intention to award, standstill period (ICTA: 10 business days) | ORPP, ICTA |
| A4 | Contract signing within 21 days of award letter | ORPP |
| A5 | **Performance security** | ICTA |

#### G.5 Suggested immediate actions (for management)

1. **Check now**, in this order: ICTA accreditation (Systems and Applications), ODPC registration, e-GP supplier registration, valid tax compliance + eTIMS, current business permit, last 3 years of audited accounts.
2. Arrange a **bid-security facility** with the bank (amounts seen: KES 150,000 to KES 3,000,000).
3. Build the **key-staff file**: for PM, architect, lead developers, QA, DevOps/security, mobile and UI/UX, keep degrees, certifications (PMP/PRINCE2, cloud, security), signed CVs and availability letters.
4. Collect **completion certificates and reference letters** for every delivered system and add them to `project.yaml`.
5. Decide whether ISO/IEC 27001 is worth pursuing (seen for financial-sector buyers) and when.
6. Note the **hard thresholds** in large national tenders (10+ years, KES 135M contracts, KES 195M turnover). For these, a joint venture with a larger firm may be the only route.

### Appendix H — Staff consent form (template; only needed if names or CVs are ever stored)

> **TechBiz Africa — Consent to process personal data for tender submissions**
>
> I, ______________________ (name), staff/associate role ______________________, consent to TechBiz Africa processing the personal data listed below **for the purpose of preparing and submitting bids and proposals for public and private tenders**, under the Data Protection Act, 2019.
>
> **Data covered:** CV; academic certificates; professional certificates; national ID or passport copy (only where a tender requires it); KRA PIN certificate (only where a tender requires it); contact details; employment and project history.
>
> **How it is used:** stored securely (encrypted) in the company's tender system; included in draft bids reviewed by the bid team; submitted to procuring entities only in bids for which I am proposed. It is not used for any other purpose.
>
> **Who can access it:** the bid team and system administrators of TechBiz Africa, and the procuring entities that receive bids in which I am proposed.
>
> **Availability letters:** I understand the company will ask me to confirm my availability for each specific bid in which I am proposed. My name will not be used in a bid without that confirmation.
>
> **Retention:** kept while I am engaged with the company and for up to ____ years afterwards, unless I withdraw consent sooner.
>
> **My rights:** I may ask to access, correct or delete my data, or withdraw this consent at any time by writing to ______________________ (data protection contact). Withdrawal does not affect bids already submitted.
>
> Signature: ____________________  Date: ____________
> For the company: ____________________ (name, title)  Date: ____________

*This template should be reviewed by the organisation's legal/data-protection adviser before use.*

### Appendix I — Version history

| Version | Date | Changes |
|---|---|---|
| 1.0 | 8 Dec 2026 | First blueprint: both portals verified, architecture, data model, extraction, eligibility, bid pack, WhatsApp/Telegram, learning, security, plan |
| 1.1 | 8 Dec 2026 | Consultancy/Non-Consultancy only; read-once rule; Compliance / Buildable / Hard gaps; capability inventory; Telegram + email first; Compliance Catalogue; Appendix G |
| 1.2 | 8 Dec 2026 | Midnight run; one complete email per tender; tender bundle; mandatory citations; Telegram archive; GitHub optional |
| 1.3 | 8 Dec 2026 | Owner-only private Telegram bot with one topic per tender; nightly Deadline Board email (earliest deadline first) |
| 1.4 | 8 Dec 2026 | Claude via subscription (testing) → API key (production); missed-run recovery; submission checklists; lots and linked tenders; ownership; staff consent; costs; clarification letters; reminders; Q&A; corrections; post-submission tracking; capacity clashes; Phase 2 roadmap |
| 1.5 | 8 Dec 2026 | Training reduced to a balanced 20-tender gold set + light history without AI |
| 1.6 | 8 Dec 2026 | Consolidated edition: Python confirmed; management summary; all sections made consistent; missing data-model tables added; decisions renumbered |
| 1.7 | 8 Dec 2026 | RFQs marked invitation-only with our registration status (§11.7); supplier-registration calls detected in all categories (§9.5); registration tracker; 10 RFQ training tenders (§8.3.3); RFQ Target List (§15.9) |
| 1.8 | 8 Dec 2026 | Entity-website check after an RFQ: official site found safely, supplier-registration info and **fees** extracted with source links, enquiry email when nothing is found (§9.6) |
| 1.9 | 8 Dec 2026 | Automatic Watch for undecided ELIGIBLE tenders, marked "Watch (auto)"; person's decision always wins; weekly nudge (§11.8) |
| 2.0 | 8 Dec 2026 | Compliance Vault replaced by **Compliance Register** (true/false, optional valid-until dates, business figures; no documents); key staff as pseudonymous role profiles (no names/CVs); no private data in GitHub or Claude (§12.3, §16) |
| 2.1 | 9 Dec 2026 | Procurement Methods Playbook for software (§9.7): 15 methods with who can bid, bot handling and when to act; method labels and ACT NOW markers; EOI, stage-1 and single-source response outputs; review window confirmed as 14 days (s.167) |
| 2.2 | 9 Dec 2026 | Training and light history limited to tenders published from **1 July 2025** (e-GP mandatory date); RFQ Target List and statistics use the same window (§8.3.0) |
| 2.3 | 9 Dec 2026 | Training no longer limited to 20 + 10: all software tenders since 1 July 2025, all methods, counted (Training Census) and learned one by one with records; 30-tender verified sample; Submission Methods Report and "How to submit" box in every email (§8.3) |
| 2.4 | 9 Dec 2026 | Method Checklists (one per method, Core/Common items, true/false answers shared with the Compliance Register); per-tender view of New / Not required / Changed items with citations (§15.10) |
| 2.5 | 9 Dec 2026 | Estimated Score out of 100 from each tender's published criteria (mandatory gate, certain/assumed technical points, pass mark); "Best chances" ranking; Scoring Guide from training; score in email subject (§11.9) |
| 2.6 | 9 Dec 2026 | Three-release plan (§20.1); Claude API cost estimate from published prices, with budget (§18.4.1); first-night mode (§8.7); missed-tender audit (§17.4); monthly management report (§17.5); approved content library (§13.9); tender document fees (§13.7); donor-funded tenders (§9.7.4); holiday warnings (§14.7); alerts for changes after submission (§8.4, §15.8) |
| 2.7 | 9 Dec 2026 | Functional Requirements Register: 68 FRs in build order with TDD tests and definition of done (715 checklist items); FR completion, local commit and progress rules; `tools/progress.py` and `tools/fr_commit.sh` (§19.4, Appendix J) |
| 2.8 | 9 Dec 2026 | Fresh session per Claude task; checkpoint after every task (`llm_task`); automatic resume after usage limits in priority order; pacing; A41–A42; FR-005 extended (§5.4.1) |
| 2.9 | 9 Dec 2026 | Claude-light production: knowledge-first rules, pattern library, local classifier, no-Claude partial analysis (§5.4.2); Buyer Map and Registration Plan with December website checks and fees (§15.11); website checks moved to R1; A43–A45; register now 70 FRs / 746 items |
| 3.0 | 15 Dec 2026 | Four decisions approved after studying 21 real tenders: Goods tenders checked for software instead of dropped (§9.0); FR-071 to FR-075 added to R1 with their tables (§7.1) and work type (§9.3.1); catalogue and checklists start from the 21 tenders (§15.5), Telegram topics (FR-079) and dashboard (FR-046) moved to R2; a person checks the 21 analyses before they are used as tests (§8.3.3). Register now 76 FRs / 840 items. Other proposals in `tender/synthesis/BOT-REQUIREMENTS-DELTA.md` are not yet approved |
| 3.1 | 15 Dec 2026 | Built on Django 6.1 and Python 3.14, starting from the K09 kit; Django models and migrations instead of SQLAlchemy and Alembic; new repository layout (App. A); go-live checks tracked in `docs/ACCEPTANCE.md`; `TENDER_CATEGORIES` now includes Goods, as approved in 3.0 |
| 3.2 | 15 Dec 2026 | Portal terms filed (§3.1.1): e-GP forbids automated access, so e-GP tenders come in by manual intake until the National Treasury agrees; PPIP stays automated. FR register and J.6 follow after build stage 1 |
| 3.3 | 15 Dec 2026 | e-GP's exception by phone recorded (§3.1.1): visible Chromium, human-like browsing, our organisation only; adapter switched on after written confirmation; manual intake kept as fallback |
| 3.4 | 15 Dec 2026 | e-GP: use the site like a normal guest user, no identification needed (R5 suffix not used on e-GP); PPRA confirmed it has no objection to the bot reading PPIP |
| 3.5 | 15 Dec 2026 | e-GP: no letter needed; e-GP's recording of the call is the evidence of acceptance for our organisation; adapter switched on once our call note is filed |
| 3.6 | 15 Dec 2026 | e-GP adapter on by default (owner's decision); `EGP_ENABLED` is the off switch; no call note needed first |
| 3.7 | 16 Dec 2026 | Owner's decision: PPIP is read every hour, e-GP at 00:00, 08:00, 12:00 and 16:00, instead of one nightly run (§8.1, Appendix B, ADR 0051) |
| 3.8 | 16 Dec 2026 | Owner's decision: go-live check A5 needs 80% mandatory recall instead of 90% (FR-020), and so does light mode's A43 (FR-042) |
| 3.9 | 17 Dec 2026 | Owner's standing approval: FR-029's A6 verdict-agreement measurement (≥ 85% on 20 tenders) moves to the stage 5 pilot; A6 stays a go-live check |
| 3.10 | 17 Dec 2026 | Owner's decision: go-live check A6 (verdict agreement ≥ 85% on 20 tenders) is waived; it no longer blocks go-live |
| 3.11 | 17 Dec 2026 | Owner's decision: the five consecutive staging nights are waived: A1 is waived, and A18 no longer needs five nights. Stage 5 goes straight to its FRs |

### Appendix J — Functional Requirements Register (TDD)

#### J.1 How the register works

- The register lives in the code repository as **`docs/FR_REGISTER.md`**. It starts as a copy of J.6 below and is the **single source of truth for build progress**. The blueprint describes *what* and *why*; the register tracks *done*.
- **76 FRs**, listed **in build order**. Numbers run FR-001 … FR-070, plus FR-071 to FR-075 and FR-079, added later and placed where they must be built. FR-076 to FR-078 are reserved for proposals not yet approved. Dependencies always point to FRs listed earlier, and Release 1 FRs never depend on Release 2 or 3.
- Each FR has:
  - **Status:** `TODO`, `IN PROGRESS`, `DONE` or `BLOCKED`;
  - **Release:** R1, R2 or R3 (§20.1);
  - **Blueprint:** the sections it implements;
  - **Depends on:** FRs that must be DONE first;
  - **Go-live check:** the §19.2 acceptance check(s) it proves, if any;
  - **Tests to write first:** specific test cases;
  - **Definition of done:** 7 standard items (Red, Green, Regression, Refactor, Acceptance, Docs/config, Commit).

#### J.2 TDD rules (apply to every FR)

1. **Tests first.** Write every test listed under *Tests to write first*, plus any others needed, before writing production code. Run them and confirm they **fail for the right reason** (Red).
2. **Minimum code.** Write the least code that makes them pass (Green). No features beyond the FR.
3. **Refactor** with the tests green: remove duplication, name things clearly, keep functions small. `ruff` and `mypy` must be clean.
4. **No live services in tests.**
   - Portal adapters are tested against **recorded fixtures** (saved JSON/HTML/PDF from the portals).
   - Claude is replaced by a **fake `LLMClient`** that returns recorded responses.
   - Email, Telegram and storage use fakes or local test containers.
   - Live checks (e.g. A1, A22) are run separately and recorded under *Acceptance*.
5. **Tests are tagged with their FR:** `@pytest.mark.fr("FR-020")`, in `tests/<area>/test_<topic>.py`. A small `conftest.py` option, `pytest --fr FR-020`, runs only that FR's tests.
6. **Coverage:** new code in each FR at least **85%** line coverage (`pytest --cov`), checked in CI.
7. **Quality tests** for AI steps (classifier recall/precision, extraction recall, citation accuracy) run on the **evaluation set** (§19.1) as separate, slower test jobs. They must meet the targets in their FR before it is DONE.
8. **A bug found later** gets a failing test first, then the fix, committed as `FR-0xx fix: <description>` against the FR it belongs to.

#### J.3 How an FR is marked complete and committed

**One FR at a time per developer.** The next FR is the **first TODO FR in the register whose dependencies are all DONE** (`tools/progress.py` shows it). For Release 1, the critical path in `docs/RELEASE-1-BUILD-PLAN.md` comes first. With two developers, each takes the next available FR; two people never work on the same FR.

Step by step:

1. **Start:** `python tools/progress.py --start FR-020`. This is refused unless all dependencies are DONE, and sets the status to `IN PROGRESS`.
2. **Write the tests** and tick each `Test:` box as its test is written and failing; then tick **Red**.
3. **Implement** until all FR tests pass; tick **Green**.
4. **Run the whole suite** (`make check`: ruff + mypy + pytest + coverage); tick **Regression**.
5. **Refactor**, re-run, tick **Refactor**.
6. **Demonstrate the go-live check** listed for the FR (if any), record the result (date, evidence) under the FR, and tick **Acceptance**. If none is listed, tick it with "n/a". If the check also needs parts that are not built yet (A11 needs ten processed tenders), record it as **PENDING** in `docs/ACCEPTANCE.md` with what it waits for, and tick. A pending check is **not** a pass: go-live needs every R1 check in that file to be PASSED.
7. **Update docs/config** that changed (settings, runbook, README); tick **Docs/config**.
8. **Complete and commit locally:** `tools/fr_commit.sh FR-020`. The script:
   - refuses if any box other than *Commit* is unticked;
   - runs `make check` and refuses if anything fails;
   - sets the status to `DONE` and ticks *Commit*;
   - makes **one local commit**: `FR-020: Requirement extraction with citations and validation`, including the code, tests and the updated register;
   - prints the new progress.
9. Move to the next FR (step 1).

**Rules:**

- An FR is **DONE only when all its checklist items are ticked**. A partly finished FR stays IN PROGRESS; the work may be committed with `WIP FR-020:` commits, but its status does not change.
- If an FR can't continue (e.g. a portal change or a missing decision), set it to `BLOCKED` with a one-line reason under the FR. Then take the next available FR.
- Commits are made **locally**. Pushing to the shared repository follows the team's policy (e.g. at the end of each day, or after each DONE FR). CI runs on push (§18.2).
- The checklist is never edited to make an FR pass. Changing an FR's tests or scope needs the tech lead's approval, noted under the FR.

#### J.4 Progress: percentage done for the whole project

`tools/progress.py` reads `docs/FR_REGISTER.md` and reports:

- **Overall progress** = ticked checklist items ÷ all checklist items (840 at the start), as a percentage. This moves with every finished test or step, not only when whole FRs finish.
- **FRs complete** = DONE FRs ÷ 76.
- **Per release:** R1, R2, R3 percentages and DONE counts.
- The FR **in progress** with its own items (e.g. *7/12*), and the **next available FR**.
- A warning if any FR is marked DONE with unticked items.

Example output:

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

*(Figures illustrative.)* The same report is sent to the owner on Telegram **every evening** during the build (`/buildprogress`), and is included in the weekly status to management until Release 3 is DONE.

#### J.5 Tools (to be created in FR-001)

The developer guide **`README.md`** (repo root) explains setup, the TDD workflow, how to mark and commit FRs, and how to use these tools.

`tools/progress.py`:

```python
#!/usr/bin/env python3
"""TenderScout build progress from docs/FR_REGISTER.md.

Usage:
  python tools/progress.py                 # print progress report
  python tools/progress.py --check FR-012  # exit 1 unless every box in FR-012 is ticked
  python tools/progress.py --done FR-012   # set FR-012 status to DONE (only if all boxes ticked)
  python tools/progress.py --start FR-012  # set FR-012 to IN PROGRESS (only if its dependencies are DONE)
"""
import re, sys, pathlib

REG = pathlib.Path(__file__).resolve().parent.parent / "docs" / "FR_REGISTER.md"
HEAD = re.compile(r"^##### (FR-\d{3}): (.+)$", re.M)
META = re.compile(r"\*\*Status:\*\* (TODO|IN PROGRESS|DONE|BLOCKED) · \*\*Release:\*\* (R\d) .*?\*\*Depends on:\*\* ([^·]+) ·")

def parse(text):
    frs, heads = {}, list(HEAD.finditer(text))
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body = text[h.start():end]
        m = META.search(body)
        deps = [] if m.group(3).strip() == "none" else [d.strip() for d in m.group(3).split(",")]
        frs[h.group(1)] = dict(title=h.group(2), status=m.group(1), release=m.group(2), deps=deps,
                               ticked=len(re.findall(r"^- \[x\]", body, re.M)),
                               total=len(re.findall(r"^- \[[ x]\]", body, re.M)))
    return frs

def pct(a, b): return 100.0 * a / b if b else 0.0

def report(frs):
    items_done = sum(f["ticked"] for f in frs.values()); items = sum(f["total"] for f in frs.values())
    done = [k for k, f in frs.items() if f["status"] == "DONE"]
    print(f"TenderScout build progress\n  Overall (checklist items): {pct(items_done, items):5.1f}%  ({items_done}/{items})")
    print(f"  FRs complete:              {pct(len(done), len(frs)):5.1f}%  ({len(done)}/{len(frs)})")
    for r in sorted({f['release'] for f in frs.values()}):
        rf = [f for f in frs.values() if f["release"] == r]
        print(f"  {r}: {pct(sum(f['ticked'] for f in rf), sum(f['total'] for f in rf)):5.1f}% of items, "
              f"{sum(f['status']=='DONE' for f in rf)}/{len(rf)} FRs done")
    for k, f in frs.items():
        if f["status"] == "IN PROGRESS":
            print(f"  In progress: {k} {f['title']} ({f['ticked']}/{f['total']} items)")
    nxt = next((k for k, f in frs.items() if f["status"] == "TODO"
                and all(frs[d]["status"] == "DONE" for d in f["deps"])), None)
    print(f"  Next FR:     {nxt} {frs[nxt]['title']}" if nxt else "  Next FR:     none available")
    bad = [k for k, f in frs.items() if f["status"] == "DONE" and f["ticked"] != f["total"]]
    if bad: print("  WARNING: marked DONE with unticked items:", ", ".join(bad))

def set_status(text, fr, new):
    h = re.search(rf"^##### {fr}: .+$", text, re.M)
    i = text.index("**Status:** ", h.end())
    j = text.index(" ·", i)
    return text[:i] + f"**Status:** {new}" + text[j:]

def main(argv):
    text = REG.read_text(encoding="utf-8"); frs = parse(text)
    if len(argv) == 3 and argv[1] in ("--check", "--done", "--start"):
        fr = argv[2]; f = frs[fr]
        if argv[1] == "--start":
            missing = [d for d in f["deps"] if frs[d]["status"] != "DONE"]
            if missing: sys.exit(f"{fr} cannot start: dependencies not DONE: {', '.join(missing)}")
            REG.write_text(set_status(text, fr, "IN PROGRESS"), encoding="utf-8"); print(f"{fr} IN PROGRESS"); return
        complete = f["ticked"] == f["total"] - 1  # the final 'Commit' box is ticked by fr_commit.sh itself
        if argv[1] == "--check":
            sys.exit(0 if complete or f["ticked"] == f["total"] else f"{fr}: {f['total']-f['ticked']} checklist items not ticked")
        if not (complete or f["ticked"] == f["total"]): sys.exit(f"{fr} cannot be DONE: checklist incomplete")
        text = set_status(text, fr, "DONE")
        start = re.search(rf"^##### {fr}: .+$", text, re.M).start()
        nxt = HEAD.search(text, start + 1)
        end = nxt.start() if nxt else len(text)
        block = text[start:end].replace("- [ ] **Commit:**", "- [x] **Commit:**")
        text = text[:start] + block + text[end:]
        REG.write_text(text, encoding="utf-8"); print(f"{fr} DONE"); return
    report(frs)

if __name__ == "__main__":
    main(sys.argv)
```

`tools/fr_commit.sh`:

```bash
#!/usr/bin/env bash
# Complete an FR and commit it locally:  tools/fr_commit.sh FR-012
set -euo pipefail
FR="$1"
PY="${PYTHON:-python3}"                         # override with PYTHON=python if needed
"$PY" tools/progress.py --check "$FR"          # every checklist item except "Commit" must be ticked
make check                                      # ruff + mypy + full pytest suite must pass
"$PY" tools/progress.py --done "$FR"           # status -> DONE, tick the Commit box
TITLE=$(grep -m1 "^##### $FR: " docs/FR_REGISTER.md | sed "s/^##### $FR: //")
git add -A
git commit -m "$FR: $TITLE" -m "Checklist complete; tests green. $("$PY" tools/progress.py | sed -n 2p | xargs)"
"$PY" tools/progress.py
```

#### J.6 The register

**Summary (build order):**

| FR | Title | Release | Depends on | Go-live check | Checklist items |
|---|---|---|---|---|---|
| FR-001 | Project skeleton, settings and configuration loader | R1 | none | — | 11 |
| FR-002 | Database schema and migrations | R1 | FR-001 | — | 12 |
| FR-003 | Object storage and file hashing | R1 | FR-001 | — | 11 |
| FR-075 | Golden fixtures and evaluation harness | R1 | FR-001 | A2, A5, A13, A31 | 14 |
| FR-004 | Audit log | R1 | FR-002 | A11 | 11 |
| FR-005 | LLM client: fresh session per task, checkpoints, auto-resume, budget guard | R1 | FR-001, FR-004 | A22, A41, A42 | 17 |
| FR-006 | Local embeddings and vector search | R1 | FR-002 | — | 10 |
| FR-007 | Scheduler, run locks and run records | R1 | FR-002 | — | 10 |
| FR-008 | Browser engine: pacing, stop conditions, network capture | R1 | FR-007, FR-003 | — | 12 |
| FR-009 | PPIP adapter: active tenders, details and documents | R1 | FR-008 | A1, A3, A4 | 11 |
| FR-010 | PPIP contracts and OCDS loader (from 1 July 2025) | R1 | FR-009 | — | 10 |
| FR-011 | e-GP adapter: active list, notice and downloads | R1 | FR-008 | A1, A3, A4 | 15 |
| FR-012 | e-GP closed, terminated, opening reports and contracts | R1 | FR-011 | — | 11 |
| FR-080 | e-GP manual intake (fallback) | R1 | FR-002, FR-003 | — | 11 |
| FR-013 | Category gate with registration-call exception | R1 | FR-009, FR-011 | — | 12 |
| FR-014 | Cross-portal de-duplication | R1 | FR-013 | — | 10 |
| FR-015 | Read-once ledger and change detection | R1 | FR-014 | — | 11 |
| FR-016 | Missed-run recovery and catch-up runs | R1 | FR-015, FR-007 | A19 | 10 |
| FR-017 | Software classifier (rules + Claude) | R1 | FR-013, FR-005 | A2 | 10 |
| FR-018 | Training Census | R1 | FR-010, FR-012, FR-017, FR-014 | A32 | 11 |
| FR-019 | Document processor: types, conversion, OCR, sections, chunks | R1 | FR-003, FR-006 | — | 11 |
| FR-071 | e-GP pack reader and known templates | R1 | FR-019 | A4, A43 | 15 |
| FR-072 | Facts with sources, conflicts and questions | R1 | FR-002, FR-019 | A3, A13 | 15 |
| FR-073 | Evaluation structure and pass marks | R1 | FR-002, FR-071, FR-072 | A35 | 15 |
| FR-020 | Requirement extraction with citations and validation | R1 | FR-019, FR-005, FR-071, FR-072, FR-073 | A5, A13 | 12 |
| FR-021 | Procurement method identification and labels | R1 | FR-020 | A31 | 10 |
| FR-074 | Work type and "nothing to build" triage | R1 | FR-017, FR-020, FR-021 | — | 14 |
| FR-022 | Submission method and "How to submit" extraction | R1 | FR-020 | A33 | 11 |
| FR-023 | One-by-one learning queue and progress | R1 | FR-018, FR-020, FR-021, FR-022 | A9, A32 | 11 |
| FR-024 | Compliance Catalogue | R1 | FR-075 | — | 12 |
| FR-025 | Method Checklists (build from training) | R1 | FR-024 | A34 | 11 |
| FR-026 | Compliance Register (true/false, dates, figures) and /comply | R1 | FR-002, FR-004 | A23 | 12 |
| FR-027 | Checklist answers and per-tender differences | R1 | FR-025, FR-026 | A34 | 11 |
| FR-028 | Staff role profiles and /staff | R1 | FR-002, FR-004 | — | 10 |
| FR-029 | Eligibility matching and verdicts | R1 | FR-020, FR-026, FR-028 | A6 | 12 |
| FR-030 | Estimated Score and "Best chances" | R1 | FR-027, FR-029, FR-073 | A35 | 15 |
| FR-031 | Tender bundle and portal-documents ZIP | R1 | FR-015, FR-003 | A16 | 10 |
| FR-032 | Per-tender email | R1 | FR-031, FR-030, FR-027, FR-022, FR-021, FR-074 | A7, A10, A16, A33 | 15 |
| FR-033 | First-night mode | R1 | FR-015, FR-030, FR-032 | A36 | 10 |
| FR-034 | Gap classification: Compliance and Hard | R1 | FR-029 | — | 10 |
| FR-035 | Automatic Watch for undecided eligible tenders | R1 | FR-029 | A30 | 10 |
| FR-036 | Verification sample (30) and gold set | R1 | FR-023 | — | 11 |
| FR-037 | Submission Methods Report and Methods profile | R1 | FR-023 | — | 10 |
| FR-038 | Scoring Guide from training | R1 | FR-023 | — | 10 |
| FR-039 | RFQ Target List | R1 | FR-023, FR-010, FR-012 | A27 | 10 |
| FR-040 | Entity website check: registration information and fees | R1 | FR-008, FR-005, FR-039 | A28, A29 | 11 |
| FR-041 | Buyer Map and Registration Plan | R1 | FR-039, FR-040, FR-023 | A45 | 13 |
| FR-042 | Knowledge-first production pipeline (Claude-light) and no-Claude fallback | R1 | FR-024, FR-025, FR-038, FR-017, FR-020 | A43, A44 | 14 |
| FR-043 | Private Telegram bot and commands | R1 | FR-031, FR-026, FR-028 | A7, A8 | 11 |
| FR-044 | Deadline Board, Best chances, pin, xlsx, ics, holiday warnings | R1 | FR-032, FR-043, FR-030 | A18, A38 | 13 |
| FR-045 | Closing reminders | R1 | FR-044 | — | 10 |
| FR-047 | Monitoring and system alerts | R1 | FR-007, FR-005 | — | 9 |
| FR-048 | Security and private-data controls | R1 | FR-026, FR-043 | A23 | 11 |
| FR-049 | Deployment, CI/CD and backups | R1 | FR-047, FR-048 | A1, A12 | 11 |
| FR-079 | Telegram topics, one per tender | R2 | FR-043 | A17 | 12 |
| FR-046 | Minimal dashboard (Compliance Register, staff, tenders) | R2 | FR-026, FR-028 | — | 10 |
| FR-050 | Portfolio sources: manual portfolio and optional GitHub | R2 | FR-002, FR-003 | A15 | 10 |
| FR-051 | Capability inventory and functional-requirement matching | R2 | FR-050, FR-006 | — | 10 |
| FR-052 | Buildable gaps | R2 | FR-051, FR-034 | — | 10 |
| FR-053 | Approved content library | R2 | FR-002, FR-004 | A40 | 10 |
| FR-054 | Draft bid pack with citations and verification annexes | R2 | FR-032, FR-053, FR-051, FR-030 | A13, A14, A20 | 12 |
| FR-055 | RFQ invitation-only handling | R2 | FR-021, FR-026 | A25 | 10 |
| FR-056 | Supplier-registration calls and tracker | R2 | FR-013, FR-020 | A26 | 10 |
| FR-057 | Event reminders | R2 | FR-045, FR-020 | — | 10 |
| FR-058 | Tender Q&A (/ask) | R2 | FR-043, FR-020, FR-006, FR-079 | A24 | 10 |
| FR-059 | Method-specific outputs: EOI, stage-1, single-source response | R2 | FR-054, FR-021 | A31 | 10 |
| FR-060 | Linked tenders and lots | R2 | FR-015, FR-020 | A21 | 10 |
| FR-061 | Donor-funded tenders and document fees | R2 | FR-020, FR-025 | A39 | 10 |
| FR-062 | Submitted bids and changes after submission | R2 | FR-015, FR-043, FR-079 | A37 | 10 |
| FR-063 | Clarification letters | R3 | FR-054 | — | 10 |
| FR-064 | Staff capacity and bid-load clashes | R3 | FR-028, FR-030 | — | 10 |
| FR-065 | Corrections loop | R3 | FR-043, FR-020 | — | 10 |
| FR-066 | Outcomes and post-award follow-up | R3 | FR-062 | — | 10 |
| FR-067 | Score calibration from results | R3 | FR-066, FR-030 | — | 9 |
| FR-068 | Monthly management report | R3 | FR-066, FR-047 | — | 9 |
| FR-069 | Missed-tender audit (manual + automatic) | R3 | FR-017, FR-043 | — | 10 |
| FR-070 | WhatsApp channel (optional) | R3 | FR-032 | — | 10 |

**Totals:** 76 FRs (R1: 53 · R2: 15 · R3: 8) · 840 checklist items · all statuses start as TODO.

**Full register with checklists:**

#### Release 1: go-live, 1 Jan 2027

##### FR-001: Project skeleton, settings and configuration loader


**Status:** TODO · **Release:** R1 · **Blueprint:** §18.3, App. A, App. B · **Depends on:** none · **Go-live check:** —


Starts from the K09 Django kit: the example feature and government-only checks are removed, Django login and admin are switched on. Python 3.14 project with folder layout from Appendix A, typed settings loaded from environment variables and `config/*.yaml`, validated at start-up.


*Tests to write first (TDD):*

- [ ] Test: Settings load from env + YAML; missing required variable raises a clear error naming it
- [ ] Test: Invalid values (e.g. `LLM_AUTH_MODE=foo`, bad cron) are rejected at start-up
- [ ] Test: `config/keywords.yaml`, `methods.yaml`, `settings.yaml` parse into typed models
- [ ] Test: `pytest`, `ruff`, `mypy` run from one command (`make check`)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-001: <title>` with this FR's checklist ticked and status set to DONE

##### FR-002: Database schema and migrations


**Status:** TODO · **Release:** R1 · **Blueprint:** §7, §8.4, §8.6, §9.6, §11.9, §12.2, §13.9, §15.10 · **Depends on:** FR-001 · **Go-live check:** —


All tables in §7 and those defined next to their features, created through reversible Django migrations and Django models.


*Scope change approved 15 December 2026 (blueprint v3.0): adds the §7.1 tables that FR-071 to FR-074 need.*

*Tests to write first (TDD):*

- [ ] Test: `manage.py migrate` then `migrate` back to zero runs cleanly on an empty database, and `makemigrations --check` finds nothing missing
- [ ] Test: Unique keys hold: `(portal, portal_key)`, `(portal, portal_doc_id)`, `(tender_id, sha256)`
- [ ] Test: Foreign keys and CHECK constraints reject invalid values (e.g. unknown verdict, unknown method_code)
- [ ] Test: pgvector extension present; vector column accepts the configured dimension
- [ ] Test: The fact, source, lot, evaluation and template tables in §7.1 exist, and only one chosen value per tender, lot and key is accepted

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-002: <title>` with this FR's checklist ticked and status set to DONE

##### FR-003: Object storage and file hashing


**Status:** TODO · **Release:** R1 · **Blueprint:** §7 (storage layout) · **Depends on:** FR-001 · **Go-live check:** —


S3-compatible storage client with the key layout in §7; SHA-256 for every stored file; server-side encryption on.


*Tests to write first (TDD):*

- [ ] Test: Upload/download round-trip returns identical bytes and the same SHA-256
- [ ] Test: Storing the same file twice does not create a second object
- [ ] Test: Keys follow the §7 layout for docs, notices, packs, bundles, boards
- [ ] Test: Missing bucket or credentials fails with a clear error, not a silent skip

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-003: <title>` with this FR's checklist ticked and status set to DONE

##### FR-075: Golden fixtures and evaluation harness

**Status:** TODO · **Release:** R1 · **Blueprint:** §19.1, §19.2, §8.3.3 · **Depends on:** FR-001 · **Go-live check:** A2, A5, A13, A31

Turns the 21 analyses into test data and measures the bot against them with one command.

*Tests to write first (TDD):*
- [ ] Test: Every fixture validates against its schema and every citation is found
- [ ] Test: A wrong number in a fixture's `normalised` value fails the number check
- [ ] Test: The recall report lists each missed mandatory item by tender and code
- [ ] Test: Matching accepts different wording for the same item and rejects a different threshold
- [ ] Test: Fixtures not yet checked by a person are reported separately and cannot pass a go-live check
- [ ] Test: Pass marks and types are normalised on loading (T10 marks, merged type names)
- [ ] Test: The harness runs offline on recorded Claude answers; live runs need an explicit flag

*Definition of done:*
- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-075: Golden fixtures and evaluation harness` with this FR's checklist ticked and status set to DONE

##### FR-004: Audit log


**Status:** TODO · **Release:** R1 · **Blueprint:** §16 (Audit), §12.3 · **Depends on:** FR-002 · **Go-live check:** A11


Every crawl, download, extraction, decision, register change and message writes an audit record (who, what, when, old → new).


*Tests to write first (TDD):*

- [ ] Test: Each audited action writes exactly one `audit_log` row with actor, action, entity and details
- [ ] Test: Compliance Register change records old and new value
- [ ] Test: Audit rows cannot be updated or deleted through the application layer
- [ ] Test: Query by tender returns its full history in time order

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-004: <title>` with this FR's checklist ticked and status set to DONE

##### FR-005: LLM client: fresh session per task, checkpoints, auto-resume, budget guard


**Status:** TODO · **Release:** R1 · **Blueprint:** §5.4, §5.4.1, §18.4.1 · **Depends on:** FR-001, FR-004 · **Go-live check:** A22, A41, A42


`LLMClient` protocol with `subscription` (Claude Code CLI, headless, tools disabled) and `api_key` (Anthropic SDK) implementations; every task in a fresh session; `llm_task` checkpoints with priority queue; automatic pause and resume at usage limits; JSON-schema validation, retries, token/cost metering and daily/monthly budget stop.


*Tests to write first (TDD):*

- [ ] Test: Fake client used in all unit tests; no test calls the real API
- [ ] Test: Invalid JSON from the model triggers one retry, then a typed error
- [ ] Test: Subscription mode builds a CLI command with tools disabled and an empty temp working directory
- [ ] Test: Usage-limit error pauses the queue and schedules a retry after the stated reset time
- [ ] Test: Daily budget exceeded → calls refused and owner alert raised (API mode)
- [ ] Test: Same evaluation inputs give equivalent outputs in both modes (A22, run manually against real services)
- [ ] Test: Every call is a fresh session: no `--continue`/`--resume`, new empty temp directory per call, no conversation history passed (A42)
- [ ] Test: Each task's input is only the chunks it needs; requests over `LLM_MAX_INPUT_TOKENS` are split, never truncated silently
- [ ] Test: Task results are saved before the next task starts; a crash or restart resumes at the first unfinished task, with no duplicates (A41)
- [ ] Test: Usage-limit hit mid-run → tasks marked WAITING_LIMIT, owner told the resume time, work resumes automatically after reset in priority order (A41)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-005: <title>` with this FR's checklist ticked and status set to DONE

##### FR-006: Local embeddings and vector search


**Status:** TODO · **Release:** R1 · **Blueprint:** §5.3 · **Depends on:** FR-002 · **Go-live check:** —


Local embedding model (e.g. `BAAI/bge-m3`) via `sentence-transformers`, batch embedding, pgvector similarity search.


*Tests to write first (TDD):*

- [ ] Test: Embedding dimension matches `EMBEDDING_DIM`
- [ ] Test: Search returns the closest chunk for a known query on a fixture corpus
- [ ] Test: Embedding runs offline (no network) in tests

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-006: <title>` with this FR's checklist ticked and status set to DONE

##### FR-007: Scheduler, run locks and run records


**Status:** TODO · **Release:** R1 · **Blueprint:** §6.1, §8.1 · **Depends on:** FR-002 · **Go-live check:** —


Celery Beat schedules in Africa/Nairobi (00:00 main run, 02:00/04:00 catch-up, 07:00 reminders…), Redis lock per portal, `crawl_run` records.


*Tests to write first (TDD):*

- [ ] Test: Schedules resolve to the right UTC times for Africa/Nairobi
- [ ] Test: A second run for the same portal is refused while one holds the lock; lock expires after TTL
- [ ] Test: `crawl_run` records start, finish, status and counters

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-007: <title>` with this FR's checklist ticked and status set to DONE

##### FR-008: Browser engine: pacing, stop conditions, network capture


**Status:** TODO · **Release:** R1 · **Blueprint:** §3.1 (R1–R8), §6.2.1 · **Depends on:** FR-007, FR-003 · **Go-live check:** —


Playwright Chromium context per portal with human pacing, `/api/` response capture, download handling, HAR and screenshot per run, stop on 403/429/CAPTCHA/login wall, back-off and circuit breaker.


*Tests to write first (TDD):*

- [ ] Test: Pacing waits are between the configured minimum and maximum (time is mocked)
- [ ] Test: 403, 429, CAPTCHA marker or login redirect → run marked HALTED and owner alerted; no retry loop
- [ ] Test: Captured JSON responses are stored for parsers; DOM fallback used when none captured
- [ ] Test: Back-off sequence 30 s → 2 min → 10 min; circuit breaker after 10 consecutive errors
- [ ] Test: Downloads are saved, hashed and uploaded; same file never downloaded twice

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-008: <title>` with this FR's checklist ticked and status set to DONE

##### FR-009: PPIP adapter: active tenders, details and documents


**Status:** TODO · **Release:** R1 · **Blueprint:** §4.1, §6.2.2 · **Depends on:** FR-008 · **Go-live check:** A1, A3, A4


Reads `/api/active-tenders` from inside the page, pages through results, parses tenders, downloads `documents[]`.


*Tests to write first (TDD):*

- [ ] Test: Parser turns a recorded `active-tenders` page into TenderStubs with correct `close_at` (Africa/Nairobi)
- [ ] Test: Paging stops at the first page older than last successful run minus 2 days
- [ ] Test: All `documents[].url` items for a fixture tender are downloaded once
- [ ] Test: Unexpected JSON shape raises a schema-drift alert instead of crashing

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-009: <title>` with this FR's checklist ticked and status set to DONE

##### FR-010: PPIP contracts and OCDS loader (from 1 July 2025)


**Status:** TODO · **Release:** R1 · **Blueprint:** §6.2.2, §8.3.0 · **Depends on:** FR-009 · **Go-live check:** —


Streams OCDS files for FY 2025/26 and 2026/27 and the published-contracts list, keeping only records from `TRAINING_START_DATE`.


*Tests to write first (TDD):*

- [ ] Test: OCDS fixture is stream-parsed without loading the whole file into memory
- [ ] Test: Records published before 2025-07-01 are skipped; awards after that date with no tender are kept as *unlinked*
- [ ] Test: Contracts link to tenders by `tender_id`/`ocid`

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-010: <title>` with this FR's checklist ticked and status set to DONE

##### FR-011: e-GP adapter: active list, notice and downloads


**Status:** TODO · **Release:** R1 · **Blueprint:** §4.2, §6.2.3 · **Depends on:** FR-008 · **Go-live check:** A1, A3, A4


Pages through the Active tab by clicking, captures `get-ten-tab-tender-details` and `get-tender-details`, saves the notice PDF, downloads documents via the browser download event.


*Scope change approved 15 December 2026 (blueprint v3.0): the notice page is the main source of the closing date; 7 of 15 sample packs never state it.*
*Scope change approved 15 December 2026 (blueprint 3.3–3.5, §3.1.1): e-GP's conditions for our organisation: visible Chromium (never headless), browsing like a normal guest user. On by default, by the owner's decision of 15 December 2026.*

*Tests to write first (TDD):*

- [ ] Test: Recorded list response parses into stubs with Tender ID, reference, PE, category, method, start/end dates (`DD/MM/YYYY HH:MM:SS`)
- [ ] Test: Notice detail fixture parses all fields in §4.2.3, including key dates
- [ ] Test: Hash-token URLs are never built by hand (only reached by clicking)
- [ ] Test: Notice saved as PDF; download handler stores each file once
- [ ] Test: Closing, opening and clarification dates, category and method are stored with the notice page as their source; a notice with no closing date is flagged, never dropped
- [ ] Test: The e-GP browser context is never headless (a headless setting is refused at start-up)
- [ ] Test: Pages are reached only by clicking from the list, at 3–8 s pacing, with the stock Chromium user agent and no login
- [ ] Test: The adapter is on by default (`EGP_ENABLED=true`), does not run when it is switched off, and stops the portal for the run on a block, CAPTCHA or login wall

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-011: <title>` with this FR's checklist ticked and status set to DONE

##### FR-012: e-GP closed, terminated, opening reports and contracts


**Status:** TODO · **Release:** R1 · **Blueprint:** §4.2.1, §4.2.4–4.2.5, §6.2.3 · **Depends on:** FR-011 · **Go-live check:** —


Reads Closed, Terminated and Opened Bid(s) tabs and the Contracts list back to 1 July 2025; parses opening reports.


*Scope change approved 15 December 2026 (blueprint 3.3, §3.1.1): same browser conditions as FR-011.*


*Tests to write first (TDD):*

- [ ] Test: Opening report fixture parses bids received, supplier names and prices; masked emails are not stored
- [ ] Test: Terminated tenders we track are marked CANCELLED
- [ ] Test: List crawl stops at the first page older than `TRAINING_START_DATE`
- [ ] Test: Uses FR-011's visible browser session and pacing; never a second browser for e-GP

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-012: <title>` with this FR's checklist ticked and status set to DONE

##### FR-080: e-GP manual intake (fallback)


**Status:** TODO · **Release:** R1 · **Blueprint:** §3.1.1 · **Depends on:** FR-002, FR-003 · **Go-live check:** —


A person's downloaded e-GP files and the tender reference come in by an upload folder and join the normal pipeline; the Telegram command for it comes with FR-043. Used whenever the e-GP adapter is switched off.


*Scope change approved 15 December 2026 (blueprint 3.2 and 3.3, §3.1.1).*

*Tests to write first (TDD):*

- [ ] Test: Files with a tender reference are stored once by hash and create or update the tender with portal `egp` and source `manual`
- [ ] Test: Intake without a tender reference is refused with a clear message
- [ ] Test: The tender keeps an "added by hand" mark and who supplied the files, ready for the email (FR-032) and the Board (FR-044) to show
- [ ] Test: Intake never opens egpkenya.go.ke

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-080: <title>` with this FR's checklist ticked and status set to DONE

##### FR-013: Category gate with registration-call exception


**Status:** TODO · **Release:** R1 · **Blueprint:** §9.0, §9.5 (detection) · **Depends on:** FR-009, FR-011 · **Go-live check:** —


Keeps Consultancy / Non-Consultancy tenders, and Goods tenders whose title, item description or notice text is software or unclear. Works tenders are dropped. Supplier-registration/prequalification calls are checked in every category.


*Scope change approved 15 December 2026 (blueprint v3.0): Goods tenders are no longer dropped automatically. Before coding, check the real category of nine goods-type sample tenders on the live list; no pack states it.*

*Tests to write first (TDD):*

- [ ] Test: Goods notices are checked from list and notice text before any download; software or unclear ones are kept, clearly non-software ones are dropped
- [ ] Test: Works tenders are dropped before any download unless they are registration calls
- [ ] Test: Every dropped tender is logged with its category and reason
- [ ] Test: A registration call filed under Goods is kept
- [ ] Test: Category matched by ID from the lookup, not by text

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-013: <title>` with this FR's checklist ticked and status set to DONE

##### FR-014: Cross-portal de-duplication


**Status:** TODO · **Release:** R1 · **Blueprint:** §6.2.4 · **Depends on:** FR-013 · **Go-live check:** —


Merges the same tender seen on both portals into one `tender` with two `tender_source` rows.


*Tests to write first (TDD):*

- [ ] Test: Same normalised reference + PE → one tender
- [ ] Test: Different reference but title similarity ≥ 0.92 and same closing date → one tender
- [ ] Test: Similar titles from different PEs stay separate

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-014: <title>` with this FR's checklist ticked and status set to DONE

##### FR-015: Read-once ledger and change detection


**Status:** TODO · **Release:** R1 · **Blueprint:** §8.4 · **Depends on:** FR-014 · **Go-live check:** —


Fingerprint per tender; unchanged tenders are skipped entirely; changes (addendum, document, date, cancellation) re-run only what changed.


*Tests to write first (TDD):*

- [ ] Test: Unchanged fingerprint → no download, no LLM call, no message
- [ ] Test: New addendum → only new files downloaded; pack version increments; UPDATED message queued
- [ ] Test: Cancellation → one CANCELLED message if previously notified
- [ ] Test: Processing order is soonest closing first

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-015: <title>` with this FR's checklist ticked and status set to DONE

##### FR-016: Missed-run recovery and catch-up runs


**Status:** TODO · **Release:** R1 · **Blueprint:** §8.5 · **Depends on:** FR-015, FR-007 · **Go-live check:** A19


Catch-up runs at 02:00 and 04:00 only for failed portals; high-water mark minus 2 days; start-up catch-up if last success > 24 h.


*Tests to write first (TDD):*

- [ ] Test: Failed 00:00 run for e-GP triggers the 02:00 catch-up for e-GP only
- [ ] Test: Tenders published during a 2-night outage are found on the next successful run
- [ ] Test: Three failed attempts → Deadline Board shows the red banner

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-016: <title>` with this FR's checklist ticked and status set to DONE

##### FR-017: Software classifier (rules + Claude)


**Status:** TODO · **Release:** R1 · **Blueprint:** §9.1–9.4 · **Depends on:** FR-013, FR-005 · **Go-live check:** A2


Keyword rules for recall, Claude confirmation on the notice for precision, WATCH band 0.4–0.6 listed as possible tenders.


*Tests to write first (TDD):*

- [ ] Test: Include/exclude keywords from Appendix C behave as specified on fixture titles
- [ ] Test: Classifier recall ≥ 95% and precision ≥ 80% on the labelled set (A2)
- [ ] Test: Confidence 0.4–0.6 → listed under "Possible software tenders"; `/promote` runs the full pipeline

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-017: <title>` with this FR's checklist ticked and status set to DONE

##### FR-018: Training Census


**Status:** TODO · **Release:** R1 · **Blueprint:** §8.3.0–8.3.1 · **Depends on:** FR-010, FR-012, FR-017, FR-014 · **Go-live check:** A32


Counts every software tender since 1 July 2025 (all methods + registration calls), tags each, sends the census with `Training_Census.xlsx`.


*Tests to write first (TDD):*

- [ ] Test: Tenders before 2025-07-01 are excluded
- [ ] Test: Each census tender has all tags in §8.3.1 (unknowns marked)
- [ ] Test: `/training exclude` removes a tender with a reason and audit row
- [ ] Test: Hand count for one month matches the census (A32)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-018: <title>` with this FR's checklist ticked and status set to DONE

##### FR-019: Document processor: types, conversion, OCR, sections, chunks


**Status:** TODO · **Release:** R1 · **Blueprint:** §6.3 · **Depends on:** FR-003, FR-006 · **Go-live check:** —


Magic-byte type detection, LibreOffice conversion, per-page text, OCR for low-text pages, section detection, chunking with page numbers, safe unzip.


*Tests to write first (TDD):*

- [ ] Test: `.doc`/`.xls` fixtures convert and extract text
- [ ] Test: A scanned page triggers OCR and records `ocr_used`
- [ ] Test: Section headings of a PPRA standard tender document are detected
- [ ] Test: Zip bomb / >500 files / path traversal are refused; nothing inside archives is executed

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-019: <title>` with this FR's checklist ticked and status set to DONE

##### FR-071: e-GP pack reader and known templates

**Status:** TODO · **Release:** R1 · **Blueprint:** §4.2, §6.3, §5.4.2 · **Depends on:** FR-019 · **Go-live check:** A4, A43

Reads an e-GP zip into labelled documents and forms, and recognises template files already reviewed.

*Tests to write first (TDD):*
- [ ] Test: Every file in the 15 fixture packs gets an `origin`, a `doc_type` and, for forms, a `form_title` from cell B1
- [ ] Test: Two forms with the same cut file name are told apart by sheet title
- [ ] Test: A sheet that declares `A1` as its size is read in full (row count equals a hand-counted fixture)
- [ ] Test: Pre-filled `YES`, `PRIME CONTRACTOR`, `PUBLIC` and garbled years are never output as answers
- [ ] Test: A missing Mark & Score workbook is recorded as "no scoring workbook", not as an error
- [ ] Test: A known template is recognised by hash and makes no Claude call; a template changed by one clause is not treated as known
- [ ] Test: Lines that differ from the reviewed template are returned with their PDF page
- [ ] Test: Names with tabs, en dashes or no UTF-8 flag are stored safely and the original path is kept

*Definition of done:*
- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-071: e-GP pack reader and known templates` with this FR's checklist ticked and status set to DONE

##### FR-072: Facts with sources, conflicts and questions

**Status:** TODO · **Release:** R1 · **Blueprint:** §7, §9.7.2, §10.4, §13.8 · **Depends on:** FR-002, FR-019 · **Go-live check:** A3, A13

Stores every value of a key fact with its source, chooses one by a fixed order, and lists conflicts and gaps as questions.

*Tests to write first (TDD):*
- [ ] Test: T17 keeps both closing dates; the board and reminders use 17 December until a person confirms
- [ ] Test: T05's addendum date replaces the original date and keeps the history
- [ ] Test: A tender with no closing date in any source becomes NEEDS_REVIEW and is listed on the board as "date missing"
- [ ] Test: `[INSERT POINTS]` gives `TEMPLATE_BLANK`; "N/A" gives `NOT_APPLICABLE`; "as per contract" gives `DEFERRED_TO_CONTRACT`
- [ ] Test: A computed date (validity plus days) is marked `COMPUTED` and shows its rule
- [ ] Test: T14 and T15 method conflicts appear with both citations
- [ ] Test: A person's choice is kept when the tender is processed again, unless an addendum changes that fact
- [ ] Test: Conflicts and gaps produce short, neutral questions in the email; nothing is sent to the entity

*Definition of done:*
- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-072: Facts with sources, conflicts and questions` with this FR's checklist ticked and status set to DONE

##### FR-073: Evaluation structure and pass marks

**Status:** TODO · **Release:** R1 · **Blueprint:** §7, §10.4, §10.6, §11.9 · **Depends on:** FR-002, FR-071, FR-072 · **Go-live check:** A35

Stores scoring tables per lot and component, with scales, minimums per criterion, and whether the score ranks bids or is only a gate.

*Tests to write first (TDD):*
- [ ] Test: All 8 Mark & Score fixtures load with the totals and minimums in section 5.3
- [ ] Test: T10 gives marks 50, score 100, pass 80 (score) = 40 (marks)
- [ ] Test: T07 gives two tables, each with its own pass mark of 70
- [ ] Test: T01 gives one table per lot
- [ ] Test: T04's pass mark of 80 out of 80 is reported as 100%, not 80%
- [ ] Test: A bid above the total but under one criterion minimum is reported as failing
- [ ] Test: T03's cancelled contents-page table is not used
- [ ] Test: `score_role` is RANKS for T01, T02 and T04, and GATE for T06 and T09

*Definition of done:*
- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-073: Evaluation structure and pass marks` with this FR's checklist ticked and status set to DONE

##### FR-020: Requirement extraction with citations and validation


**Status:** TODO · **Release:** R1 · **Blueprint:** §10.1–10.5, §13.5 · **Depends on:** FR-019, FR-005, FR-071, FR-072, FR-073 · **Go-live check:** A5, A13


Extracts Mandatory / Technical / Financial / Post-qualification requirements with codes, normalised values, page and snippet; validates snippets; missed-items pass.


*Scope change approved 15 December 2026 (blueprint v3.0): now builds on the pack reader, sourced facts and evaluation structure.*
*Scope change approved 16 December 2026 by the owner: the A5 target is 80% mandatory recall (was 90%).*

*Tests to write first (TDD):*

- [ ] Test: Every extracted item has `source_document`, `source_page` and `source_snippet`
- [ ] Test: Snippet not found on the page (fuzzy < 0.9) → item kept and marked UNVERIFIED
- [ ] Test: Numbers (KES amounts, years, pass marks) are normalised and match the snippet
- [ ] Test: Mandatory recall ≥ 80% on the verified sample (A5)
- [ ] Test: Text in a document that tries to instruct the model is treated as data (prompt-injection fixture)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-020: <title>` with this FR's checklist ticked and status set to DONE

##### FR-021: Procurement method identification and labels


**Status:** TODO · **Release:** R1 · **Blueprint:** §9.7.1–9.7.2 · **Depends on:** FR-020 · **Go-live check:** A31


Maps portal method fields and document wording to the 15 method labels; documents win over the field when they disagree.


*Tests to write first (TDD):*

- [ ] Test: Each of 8+ method fixtures gets the right label (≥ 95%)
- [ ] Test: "Notice of intention to use single-source" → SINGLE-SOURCE INTENT marked ACT NOW
- [ ] Test: Field says Open Tender but documents say two-stage → TWO-STAGE, with a note

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-021: <title>` with this FR's checklist ticked and status set to DONE

##### FR-074: Work type and "nothing to build" triage

**Status:** TODO · **Release:** R1 · **Blueprint:** §9.3, §9.7.1, §11.2 · **Depends on:** FR-017, FR-020, FR-021 · **Go-live check:** —

Labels what the tender really asks for, and keeps licence, support, direct and locked tenders out of the main queue.

*Tests to write first (TDD):*
- [ ] Test: T16 and T17 are `LICENCES_ONLY`, T18 is `SUPPORT_MAINTENANCE`; each sets `nothing_to_build`
- [ ] Test: T21 is kept as buildable although its documents are goods-type
- [ ] Test: T13 stores Atos as the named supplier and goes to the digest with no draft
- [ ] Test: T14 (documents disagree on the method) gets a low-priority "confirm the method" note
- [ ] Test: T12's mandatory AGPO Youth certificate marks the tender as reserved although the method is OPEN
- [ ] Test: A tender with several systems of different types takes the label of the main one and lists the others
- [ ] Test: Every triaged-out tender stays searchable and appears in the digest with its reason

*Definition of done:*
- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-074: Work type and "nothing to build" triage` with this FR's checklist ticked and status set to DONE

##### FR-022: Submission method and "How to submit" extraction


**Status:** TODO · **Release:** R1 · **Blueprint:** §8.3.4, §13.7 · **Depends on:** FR-020 · **Go-live check:** A33


Records e-GP / physical / email / mixed submission with envelopes, forms, venue, copies, labelling and citations.


*Tests to write first (TDD):*

- [ ] Test: Physical fixture yields venue, copies, envelope rules and label text
- [ ] Test: e-GP fixture yields envelope and form names
- [ ] Test: Mixed submission recorded with each part's channel
- [ ] Test: Entity's usual channel differs → warning text produced

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-022: <title>` with this FR's checklist ticked and status set to DONE

##### FR-023: One-by-one learning queue and progress


**Status:** TODO · **Release:** R1 · **Blueprint:** §8.3.2 · **Depends on:** FR-018, FR-020, FR-021, FR-022 · **Go-live check:** A9, A32


Newest-first queue; each tender fully processed before the next; per-tender status; daily progress message; failures recorded, never dropped.


*Tests to write first (TDD):*

- [ ] Test: Queue order is newest first
- [ ] Test: Status moves QUEUED → DOWNLOADED → EXTRACTED → DONE; failures record a reason
- [ ] Test: Usage-limit pause resumes from the same tender
- [ ] Test: Daily Telegram progress shows learned / total / failed / ETA

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-023: <title>` with this FR's checklist ticked and status set to DONE

##### FR-024: Compliance Catalogue


**Status:** TODO · **Release:** R1 · **Blueprint:** §15.5 · **Depends on:** FR-075 · **Go-live check:** —


Normalises requirements across learned tenders by stage, level and method, with counts, thresholds, sources and our status.


*Scope change approved 15 December 2026 (blueprint v3.0): starts from the 21 analysed tenders, so the first email no longer waits for the census; training refreshes it.*

*Tests to write first (TDD):*

- [ ] Test: Two wordings of tax compliance merge into one `TAX_COMPLIANCE` item
- [ ] Test: Counts shown as "n of N" until 50+ tenders, then %
- [ ] Test: Items are split by method and by firm/staff level
- [ ] Test: Version 1 loads from the 21-tender synthesis (`compliance-catalogue.yaml`), is labelled "sample of 21 tenders", and needs no census
- [ ] Test: Learned tenders refresh the counts later without losing people's answers

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-024: <title>` with this FR's checklist ticked and status set to DONE

##### FR-025: Method Checklists (build from training)


**Status:** TODO · **Release:** R1 · **Blueprint:** §15.10.1 · **Depends on:** FR-024 · **Go-live check:** A34


Builds one checklist per method from learned tenders: Core (≥ 50%), Common (20–49%), with frequencies and example citations; versioned.


*Scope change approved 15 December 2026 (blueprint v3.0): the first checklists come from `METHOD-CHECKLISTS.md` in the same synthesis; training refreshes them.*

*Tests to write first (TDD):*

- [ ] Test: Fixture of 10 RFQs where an item appears in 6 → Core; in 3 → Common; in 1 → excluded
- [ ] Test: Thresholds read from settings
- [ ] Test: Joining/leaving items produce an announcement on rebuild
- [ ] Test: `Method_Checklists.xlsx` has one sheet per method

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-025: <title>` with this FR's checklist ticked and status set to DONE

##### FR-026: Compliance Register (true/false, dates, figures) and /comply


**Status:** TODO · **Release:** R1 · **Blueprint:** §12.3 · **Depends on:** FR-002, FR-004 · **Go-live check:** A23


Status-only register: true/false/unknown, optional valid-until, figures; encrypted; never in Git; updated from Telegram/dashboard.


*Tests to write first (TDD):*

- [ ] Test: `/comply TAX_COMPLIANCE true 30/06/2027` stores held=true and the date, with an audit row
- [ ] Test: Unknown keys are created with held = null (unknown)
- [ ] Test: Expiry alerts fire at 30/14/3 days; items without dates get the monthly prompt
- [ ] Test: `compliance_status.yaml` is in `.gitignore` and the CI secret scan blocks it
- [ ] Test: No file upload path exists for certificates (A23)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-026: <title>` with this FR's checklist ticked and status set to DONE

##### FR-027: Checklist answers and per-tender differences


**Status:** TODO · **Release:** R1 · **Blueprint:** §15.10.2–15.10.3 · **Depends on:** FR-025, FR-026 · **Go-live check:** A34


True/false answers via `/checklist` buttons (and the dashboard from R2); per tender: standard checklist with ✅/❌/❓ and 🆕 New / ➖ Not required / 🔁 Changed with citations.


*Tests to write first (TDD):*

- [ ] Test: Item asked but not in checklist → NEW with citation and a true/false question
- [ ] Test: Checklist item not asked → NOT_REQUIRED
- [ ] Test: Same item, different threshold (CR12 3 months vs usual 6) → CHANGED
- [ ] Test: Answering a NEW item saves it to the register and it shows answered on the next tender

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-027: <title>` with this FR's checklist ticked and status set to DONE

##### FR-028: Staff role profiles and /staff


**Status:** TODO · **Release:** R1 · **Blueprint:** §12.3 · **Depends on:** FR-002, FR-004 · **Go-live check:** —


Pseudonymous role profiles (code, role, degree, years, certifications true/false, availability). No names or documents.


*Tests to write first (TDD):*

- [ ] Test: `/staff PM-1 ...` creates/updates a profile with an audit row
- [ ] Test: Fields for names, IDs or files do not exist in the model
- [ ] Test: Profiles are matched to key-staff requirements by role, degree, years and certification

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-028: <title>` with this FR's checklist ticked and status set to DONE

##### FR-029: Eligibility matching and verdicts


**Status:** TODO · **Release:** R1 · **Blueprint:** §11.1–11.2, §11.4 · **Depends on:** FR-020, FR-026, FR-028 · **Go-live check:** A6


Matches requirements to register, staff and figures; produces ELIGIBLE / WITH GAPS / NOT ELIGIBLE / NEEDS REVIEW per rules in §11.2.
*Scope change approved 17 December 2026 by the owner (standing approval of the build recommendations): the A6 agreement measurement moves from this FR to the stage 5 pilot, because it needs 20 live tenders processed by the bot and the Bid Manager's verdict on each. A6 stays a go-live check.*
*Scope change approved 17 December 2026 by the owner: go-live check A6 (≥ 85% verdict agreement on 20 tenders) is waived. It is not measured in the pilot and does not block go-live. The owner is satisfied with the Bid Manager's check of the requirement lists (four golden tenders, 16 Dec); verdict agreement itself was never measured.*


*Tests to write first (TDD):*

- [ ] Test: Held item with valid-until after closing → MET; expiring before closing → PARTIAL "renew before"
- [ ] Test: Held item with no date → MET with "expiry date not recorded"
- [ ] Test: Mandatory HARD gap → NOT ELIGIBLE; obtainable compliance gap → WITH GAPS
- [ ] Test: Average mandatory confidence < 0.75 → NEEDS REVIEW
- [ ] Test: Verdict agreement with the Bid Manager can be scored by `make quality` from `tests/golden/verdicts.json` (optional; A6 waived by the owner)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-029: <title>` with this FR's checklist ticked and status set to DONE

##### FR-030: Estimated Score and "Best chances"


**Status:** TODO · **Release:** R1 · **Blueprint:** §11.9.1–11.9.2 · **Depends on:** FR-027, FR-029, FR-073 · **Go-live check:** A35


Mandatory gate, technical score from the tender's own table (certain / assumed / waiting points), yes/no share for RFQs, pass-mark comparison, ranking.


*Scope change approved 15 December 2026 (blueprint v3.0): uses the pass marks and score role stored by FR-073.*

*Tests to write first (TDD):*

- [ ] Test: Objective criterion with point bands gives exactly the manual-calculation points
- [ ] Test: Subjective criterion gets the configured assumed share (default 70%)
- [ ] Test: Unanswered (❓) criterion scores 0 and is listed as waiting
- [ ] Test: Any mandatory ❌ → FAIL shown with the would-be score greyed
- [ ] Test: Table totalling 80 is scaled to 100
- [ ] Test: "Best chances" sorts PASS tenders by score, highest first
- [ ] Test: A bid above the total pass mark but under one criterion minimum is not shown as PASS
- [ ] Test: Where the score is only a gate, the result says that price decides

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-030: <title>` with this FR's checklist ticked and status set to DONE

##### FR-031: Tender bundle and portal-documents ZIP


**Status:** TODO · **Release:** R1 · **Blueprint:** §13.6 · **Depends on:** FR-015, FR-003 · **Go-live check:** A16


Per-tender bundle with original file names in portal order, notice PDF, requirements xlsx; ZIP of portal documents exactly as downloaded.


*Tests to write first (TDD):*

- [ ] Test: ZIP contains every portal document with original names and order prefix
- [ ] Test: Original ZIPs from the portal are kept untouched
- [ ] Test: Bundle README lists TD-IDs with SHA-256

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-031: <title>` with this FR's checklist ticked and status set to DONE

##### FR-032: Per-tender email


**Status:** TODO · **Release:** R1 · **Blueprint:** §14.5, §8.3.4 · **Depends on:** FR-031, FR-030, FR-027, FR-022, FR-021, FR-074 · **Go-live check:** A7, A10, A16, A33


One email per tender when it finishes: verdict + score, How to submit, Checklist, all notice fields, document register, requirements with citations, gaps; attachments; size splitting; threading of updates.


*Scope change approved 15 December 2026 (blueprint v3.0): shows conflicts and questions (FR-072) and follows the work-type triage (FR-074).*

*Tests to write first (TDD):*

- [ ] Test: Subject format includes verdict, score, ref, title, closing date
- [ ] Test: Body contains every captured notice field (no field dropped)
- [ ] Test: Attachments over `EMAIL_MAX_MB` are split into "Part n of m" emails in the same thread
- [ ] Test: Update emails reply in the original thread with a "What changed" box
- [ ] Test: Idempotency: same tender/version/recipient is never sent twice
- [ ] Test: Conflicting values are shown with both sources, and open questions are listed
- [ ] Test: Tenders with nothing to build go to the digest with their reason, not to a full email
- [ ] Test: A tender that came by manual intake (FR-080) is shown as added by hand

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-032: <title>` with this FR's checklist ticked and status set to DONE

##### FR-033: First-night mode


**Status:** TODO · **Release:** R1 · **Blueprint:** §8.7 · **Depends on:** FR-015, FR-030, FR-032 · **Go-live check:** A36


On go-live night only: full emails for score ≥ 70 with mandatory PASS or closing within 7 days; others archived; switches itself off.


*Tests to write first (TDD):*

- [ ] Test: With `first_night_mode=true`, a tender scoring 65 closing in 20 days gets no email but is archived and on the board
- [ ] Test: A tender closing in 5 days is emailed regardless of score
- [ ] Test: Flag turns false after the run; night 2 follows normal rules

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-033: <title>` with this FR's checklist ticked and status set to DONE

##### FR-034: Gap classification: Compliance and Hard


**Status:** TODO · **Release:** R1 · **Blueprint:** §11.5 · **Depends on:** FR-029 · **Go-live check:** —


Every unmet item is classified COMPLIANCE or HARD (BUILDABLE comes in R2) with recommended action and lead time.


*Tests to write first (TDD):*

- [ ] Test: Missing/expired register item → COMPLIANCE with action text
- [ ] Test: Turnover/years/contract-value threshold not met → HARD with JV suggestion when JVs are allowed
- [ ] Test: Compliance gap with lead time longer than days to closing → counted as blocking

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-034: <title>` with this FR's checklist ticked and status set to DONE

##### FR-035: Automatic Watch for undecided eligible tenders


**Status:** TODO · **Release:** R1 · **Blueprint:** §11.8 · **Depends on:** FR-029 · **Go-live check:** A30


Undecided ELIGIBLE tenders become WATCH with `decided_by='AUTO'`; a person's decision always wins.


*Tests to write first (TDD):*

- [ ] Test: No decision + ELIGIBLE → WATCH (auto)
- [ ] Test: Person sets SKIP → never overwritten by AUTO
- [ ] Test: NOT ELIGIBLE / NEEDS REVIEW → not auto-watched

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-035: <title>` with this FR's checklist ticked and status set to DONE

##### FR-036: Verification sample (30) and gold set


**Status:** TODO · **Release:** R1 · **Blueprint:** §8.3.3 · **Depends on:** FR-023 · **Go-live check:** —


Picks a 30-tender sample covering all methods, sizes, buyer types and portals; records verification; re-extracts all tenders of a mistaken type.


*Scope change approved 15 December 2026 (blueprint v3.0): the human check starts with the 21 analysed tenders, then the 30-tender sample.*

*Tests to write first (TDD):*

- [ ] Test: Sample covers every method present in the census
- [ ] Test: Verification by the Bid Manager is recorded per tender
- [ ] Test: A correction tagged with a tender type queues re-extraction of all tenders of that type
- [ ] Test: The 21 fixtures from FR-075 are checked first, in the order in blueprint §8.3.3, and each records who checked it and when

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-036: <title>` with this FR's checklist ticked and status set to DONE

##### FR-037: Submission Methods Report and Methods profile


**Status:** TODO · **Release:** R1 · **Blueprint:** §8.3.4–8.3.5 · **Depends on:** FR-023 · **Go-live check:** —


Share of e-GP / physical / email by entity, buyer type and method; usual venue/copies per entity; median publication-to-closing days per method.


*Tests to write first (TDD):*

- [ ] Test: Per-entity usual channel computed from fixtures
- [ ] Test: Median days per method computed correctly
- [ ] Test: Report exported to xlsx and email

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-037: <title>` with this FR's checklist ticked and status set to DONE

##### FR-038: Scoring Guide from training


**Status:** TODO · **Release:** R1 · **Blueprint:** §11.9.3 · **Depends on:** FR-023 · **Go-live check:** —


Records every scoring table by method: usual criteria, points and pass marks; provides defaults when a table can't be read.


*Tests to write first (TDD):*

- [ ] Test: Scoring tables from fixtures are stored by method
- [ ] Test: Typical ranges per criterion computed
- [ ] Test: Tender without a readable table uses the method default and the email says so

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-038: <title>` with this FR's checklist ticked and status set to DONE

##### FR-039: RFQ Target List


**Status:** TODO · **Release:** R1 · **Blueprint:** §15.9 · **Depends on:** FR-023, FR-010, FR-012 · **Go-live check:** A27


Ranks entities by software RFQs (last 6 months ×2 + earlier since 1 July 2025 + value band) with winners, registration info and our status.


*Tests to write first (TDD):*

- [ ] Test: Ranking formula reproduces a hand-calculated fixture ranking
- [ ] Test: Entities with registration status REGISTERED are shown as such
- [ ] Test: Delivered as xlsx + `/rfqtargets`

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-039: <title>` with this FR's checklist ticked and status set to DONE

##### FR-040: Entity website check: registration information and fees


**Status:** TODO · **Release:** R1 · **Blueprint:** §9.6, §15.11 · **Depends on:** FR-008, FR-005, FR-039 · **Go-live check:** A28, A29


Finds the official domain safely, reads at most 30 pages read-only, extracts registration info and fees with sources, or produces an enquiry email.


*Tests to write first (TDD):*

- [ ] Test: Domain taken from documents/email first; search-only domains need owner confirmation
- [ ] Test: Never submits forms, logs in or exceeds the page limit (A29)
- [ ] Test: No fee mentioned → "No fee stated on the website"
- [ ] Test: Every extracted item has a URL and read date

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-040: <title>` with this FR's checklist ticked and status set to DONE

##### FR-041: Buyer Map and Registration Plan


**Status:** TODO · **Release:** R1 · **Blueprint:** §15.11 · **Depends on:** FR-039, FR-040, FR-023 · **Go-live check:** A45


Profiles every procuring entity with software tenders since 1 July 2025: methods used, counts, values, whether registration is needed first, registration requirements and fees (from website checks run in December), and a worth-registering ranking.


*Tests to write first (TDD):*

- [ ] Test: Entity profile counts tenders by method correctly on a fixture set
- [ ] Test: Entity with RFQs or restricted tenders, or a registration call, is marked 'registration needed first'
- [ ] Test: Fees shown only with a source link and read date; 'No fee stated' when absent
- [ ] Test: Worth-registering ranking reproduces a hand-calculated fixture (opportunities × typical value vs fee)
- [ ] Test: Website checks for the top entities complete in December within the page and politeness limits
- [ ] Test: `Buyer_Map_and_Registration_Plan.xlsx` and email produced (v1 18 Dec, v2 30 Dec)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-041: <title>` with this FR's checklist ticked and status set to DONE

##### FR-042: Knowledge-first production pipeline (Claude-light) and no-Claude fallback


**Status:** TODO · **Release:** R1 · **Blueprint:** §5.4.2 · **Depends on:** FR-024, FR-025, FR-038, FR-017, FR-020 · **Go-live check:** A43, A44

*Scope change approved 16 December 2026 by the owner: light mode needs 80% mandatory recall (was 90%), as A5.*

After training, rules and stored knowledge handle routine work: local software classifier, requirement pattern library from the catalogue, rule-based reading of common scoring tables. Claude is called only for unmatched text, unreadable scoring tables, drafts for Pursue tenders and questions. Without Claude, a 'partial analysis' is still delivered.


*Tests to write first (TDD):*

- [ ] Test: Local classifier trained on census labels reaches recall ≥ 95% / precision ≥ 80% on held-out tenders without Claude
- [ ] Test: Known requirement wording (e.g. tax compliance, CR12 within 6 months) is matched to the right item key with page found by text search, no Claude call
- [ ] Test: Text not matched by any pattern is sent to Claude as a small task (unmatched paragraphs only)
- [ ] Test: A common scoring-table layout is parsed by rules; an unusual layout falls back to Claude
- [ ] Test: With `LLM_PRODUCTION_MODE=off` (or during a usage-limit pause) every tender email is still sent, marked 'partial analysis', listing what was not checked
- [ ] Test: In light mode, Claude tokens per tender are at least 70% lower than full mode on the evaluation set, with mandatory recall still ≥ 80%
- [ ] Test: New wording confirmed by Claude or by a correction is added to the pattern library (patterns grow over time)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-042: <title>` with this FR's checklist ticked and status set to DONE

##### FR-043: Private Telegram bot and commands


**Status:** TODO · **Release:** R1 · **Blueprint:** §14.3 · **Depends on:** FR-031, FR-026, FR-028 · **Go-live check:** A7, A8


Owner-only bot: alerts with the portal-documents ZIP in the main chat, and all commands. One topic per tender follows in R2 (FR-079).


*Scope change approved 15 December 2026 (blueprint v3.0): topics moved to FR-079 (R2); none of their tests were dropped.*

*Tests to write first (TDD):*

- [ ] Test: Messages from any user other than `TELEGRAM_OWNER_USER_ID` are ignored and logged
- [ ] Test: Each tender alert is posted in the main chat with its buttons and the portal-documents ZIP
- [ ] Test: Commands work from the main chat
- [ ] Test: The manual intake command passes files and a tender reference to FR-080's intake

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-043: <title>` with this FR's checklist ticked and status set to DONE

##### FR-044: Deadline Board, Best chances, pin, xlsx, ics, holiday warnings


**Status:** TODO · **Release:** R1 · **Blueprint:** §14.7 · **Depends on:** FR-032, FR-043, FR-030 · **Go-live check:** A18, A38


Final email of the night after all tenders are done (or 06:30 cut-off), earliest closing first, plus Best chances, registration calls, compliance warnings, holiday/weekend warnings; xlsx + ics; pinned in Telegram.


*Tests to write first (TDD):*

- [ ] Test: Sent only after the run's group completes, or at the cut-off with "still processing" rows
- [ ] Test: Rows sorted by current closing date ascending
- [ ] Test: Closing on or right after a Kenyan public holiday/weekend shows the warning
- [ ] Test: ics contains one event per closing and per clarification deadline
- [ ] Test: Sent every night even with no new tenders
- [ ] Test: A tender that came by manual intake (FR-080) is shown as added by hand

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-044: <title>` with this FR's checklist ticked and status set to DONE

##### FR-045: Closing reminders


**Status:** TODO · **Release:** R1 · **Blueprint:** §8.1 · **Depends on:** FR-044 · **Go-live check:** —


7 d / 3 d / 24 h reminders for PURSUE and WATCH (incl. auto) tenders, by email and Telegram.


*Tests to write first (TDD):*

- [ ] Test: Reminder times computed from the current closing date
- [ ] Test: SKIP tenders get no reminders
- [ ] Test: Closing date change reschedules reminders

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-045: <title>` with this FR's checklist ticked and status set to DONE

##### FR-047: Monitoring and system alerts


**Status:** TODO · **Release:** R1 · **Blueprint:** §17.1–17.2 · **Depends on:** FR-007, FR-005 · **Go-live check:** —


Prometheus metrics, Sentry, structured logs; alerts for halted portals, drift, zero tenders, missed runs, budget, usage limits, topic failures.


*Tests to write first (TDD):*

- [ ] Test: Each alert condition in §17.2 fires once with the right message
- [ ] Test: Metrics `llm_tokens_total` and `llm_cost_usd_total` increase with fake LLM calls

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-047: <title>` with this FR's checklist ticked and status set to DONE

##### FR-048: Security and private-data controls


**Status:** TODO · **Release:** R1 · **Blueprint:** §16, §12.3 · **Depends on:** FR-026, FR-043 · **Go-live check:** A23


Secrets in a secret manager, application-level encryption, no certificates/CVs stored, CI secret scanning, sandboxed parsing, ClamAV.


*Tests to write first (TDD):*

- [ ] Test: Encrypted columns are not readable in the database without the key
- [ ] Test: Repository scan finds no compliance status or secrets
- [ ] Test: Parser worker has no access to secrets (container config test)
- [ ] Test: Malicious PDF/ZIP fixtures are contained

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-048: <title>` with this FR's checklist ticked and status set to DONE

##### FR-049: Deployment, CI/CD and backups


**Status:** TODO · **Release:** R1 · **Blueprint:** §18.1–18.2, §16 · **Depends on:** FR-047, FR-048 · **Go-live check:** A1, A12


Docker Compose stack, GitHub Actions (lint, types, tests, build), staging and production, daily backups with a tested restore.


*Tests to write first (TDD):*

- [ ] Test: CI fails on any failing test, ruff or mypy error
- [ ] Test: Staging deploy from `main`; production needs manual approval
- [ ] Test: Backup restore into a clean database succeeds (A12)
- [ ] Test: Five consecutive staging nights succeed (A1)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-049: <title>` with this FR's checklist ticked and status set to DONE

#### Release 2: by 15 Jan 2027

##### FR-079: Telegram topics, one per tender

**Status:** TODO · **Release:** R2 · **Blueprint:** §14.6 · **Depends on:** FR-043 · **Go-live check:** A17

One topic per tender in the owner's private chat with all files; topic self-test and owner-only group fallback. Split from FR-043 on 15 December 2026. (FR-076 to FR-078 are reserved for proposals not yet approved.)

*Tests to write first (TDD):*
- [ ] Test: First notification creates a topic named `<date> | <ref> | <title>` and stores its ID
- [ ] Test: All documents, ZIP, notice and requirements are posted into the topic
- [ ] Test: Topic post failure switches to the fallback group
- [ ] Test: Commands work from the main chat regardless of topic
- [ ] Test: Open tenders first alerted in R1 get a topic without a second alert

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-079: <title>` with this FR's checklist ticked and status set to DONE

##### FR-046: Minimal dashboard (Compliance Register, staff, tenders)


**Status:** TODO · **Release:** R2 · **Blueprint:** §6.9 · **Depends on:** FR-026, FR-028 · **Go-live check:** —


Django admin and HTMX pages behind SSO for the Compliance Register, staff profiles, checklist answers and tender list.


*Scope change approved 15 December 2026 (blueprint v3.0): moved from R1 to R2. Until then the register, staff profiles and checklists are kept through Telegram commands.*

*Tests to write first (TDD):*

- [ ] Test: Unauthenticated access is redirected to SSO
- [ ] Test: Register edits from the dashboard write audit rows
- [ ] Test: Checklist tick boxes save true/false

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-046: <title>` with this FR's checklist ticked and status set to DONE

##### FR-050: Portfolio sources: manual portfolio and optional GitHub


**Status:** TODO · **Release:** R2 · **Blueprint:** §12.0–12.1 · **Depends on:** FR-002, FR-003 · **Go-live check:** A15


Manual project form with screenshots and true/false evidence flags; optional GitHub App indexer for `portfolio/project.yaml`; pipeline never fails without GitHub.


*Tests to write first (TDD):*

- [ ] Test: Invalid `project.yaml` produces an owner warning naming the repo
- [ ] Test: No client contact details or certificates accepted in project data
- [ ] Test: With `GITHUB_ENABLED=false` the whole pipeline completes with placeholders (A15)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-050: <title>` with this FR's checklist ticked and status set to DONE

##### FR-051: Capability inventory and functional-requirement matching


**Status:** TODO · **Release:** R2 · **Blueprint:** §12.2 · **Depends on:** FR-050, FR-006 · **Go-live check:** —


Declared features, code signals and README into `capability`; matches FR/TR items to MET / MET-UNVERIFIED / gap.


*Tests to write first (TDD):*

- [ ] Test: Declared feature with screenshot → MET
- [ ] Test: Code signal only (e.g. `MPESA_CONSUMER_KEY`) → MET-UNVERIFIED
- [ ] Test: No match → gap passed to gap classification

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-051: <title>` with this FR's checklist ticked and status set to DONE

##### FR-052: Buildable gaps


**Status:** TODO · **Release:** R2 · **Blueprint:** §11.5 · **Depends on:** FR-051, FR-034 · **Go-live check:** —


Classifies functional gaps buildable with our delivery stack, with approach, effort S/M/L and demo feasibility.


*Tests to write first (TDD):*

- [ ] Test: Gap within stack and time → BUILDABLE with effort
- [ ] Test: Effort larger than days to closing → HARD ("not enough time")
- [ ] Test: Buildable items counted at 50% in the fit score

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-052: <title>` with this FR's checklist ticked and status set to DONE

##### FR-053: Approved content library


**Status:** TODO · **Release:** R2 · **Blueprint:** §13.9 · **Depends on:** FR-002, FR-004 · **Go-live check:** A40


Versioned sections with owner and approval; drafts reuse approved sections and cite the version; submitted text can be added as drafts.


*Tests to write first (TDD):*

- [ ] Test: Only APPROVED sections are used in drafts
- [ ] Test: Draft cites `[Library: <title> v<n>]`
- [ ] Test: Sections older than 12 months are flagged

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-053: <title>` with this FR's checklist ticked and status set to DONE

##### FR-054: Draft bid pack with citations and verification annexes


**Status:** TODO · **Release:** R2 · **Blueprint:** §13.1–13.5, §13.3 · **Depends on:** FR-032, FR-053, FR-051, FR-030 · **Go-live check:** A13, A14, A20


Word draft with the §13.2 structure, screenshots under the FR they prove, Word comments with source snippets, source register, citation index, reviewer checklist, submission checklist.


*Tests to write first (TDD):*

- [ ] Test: Generator refuses a requirement without a citation
- [ ] Test: Every number in the draft matches its extracted value
- [ ] Test: Screenshot placed under the matching FR; placeholder when none
- [ ] Test: Annexes A–C present; reviewer checklist has one row per citation
- [ ] Test: Citation spot-check accuracy ≥ 98% (A14)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-054: <title>` with this FR's checklist ticked and status set to DONE

##### FR-055: RFQ invitation-only handling


**Status:** TODO · **Release:** R2 · **Blueprint:** §11.7 · **Depends on:** FR-021, FR-026 · **Go-live check:** A25


RFQ/restricted tenders marked invitation-only with our registration status; drafts only when registered (configurable).


*Tests to write first (TDD):*

- [ ] Test: RFQ from a NOT_REGISTERED entity → 🔒 label, no draft by default
- [ ] Test: RFQ from a REGISTERED entity → draft prepared and "check e-GP invitation" text
- [ ] Test: Label appears in email, topic and board

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-055: <title>` with this FR's checklist ticked and status set to DONE

##### FR-056: Supplier-registration calls and tracker


**Status:** TODO · **Release:** R2 · **Blueprint:** §9.5 · **Depends on:** FR-013, FR-020 · **Go-live check:** A26


Detects registration/prequalification calls in all categories, checks for ICT categories, alerts HIGH PRIORITY, keeps the registration tracker.


*Tests to write first (TDD):*

- [ ] Test: Call with an ICT category → HIGH PRIORITY alert and top of board
- [ ] Test: Call with only works/catering categories → digest only
- [ ] Test: `/registered AFA approved 30/06/2027` updates the tracker; reminder 30 days before expiry

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-056: <title>` with this FR's checklist ticked and status set to DONE

##### FR-057: Event reminders


**Status:** TODO · **Release:** R2 · **Blueprint:** §14.8 · **Depends on:** FR-045, FR-020 · **Go-live check:** —


Clarification deadline, pre-bid meeting, site visit, opening, bid validity and security expiry reminders; MANDATORY marking.


*Tests to write first (TDD):*

- [ ] Test: Mandatory pre-bid meeting reminder marked MANDATORY
- [ ] Test: All events included in the ics file
- [ ] Test: Changed event dates reschedule reminders

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-057: <title>` with this FR's checklist ticked and status set to DONE

##### FR-058: Tender Q&A (/ask)


**Status:** TODO · **Release:** R2 · **Blueprint:** §14.6 · **Depends on:** FR-043, FR-020, FR-006, FR-079 · **Go-live check:** A24


Answers from that tender's documents only, with citations; says "not stated" when absent.


*Tests to write first (TDD):*

- [ ] Test: Answer cites TD page and clause
- [ ] Test: Question about something not in the documents → "not stated in the documents"
- [ ] Test: Answer posted in the tender's topic

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-058: <title>` with this FR's checklist ticked and status set to DONE

##### FR-059: Method-specific outputs: EOI, stage-1, single-source response


**Status:** TODO · **Release:** R2 · **Blueprint:** §9.7.1 · **Depends on:** FR-054, FR-021 · **Go-live check:** A31


EOI draft (no price), two-stage stage-1 technical draft, single-source response letter with ACT NOW.


*Tests to write first (TDD):*

- [ ] Test: EOI tender produces an EOI draft without a financial section
- [ ] Test: Single-source intent produces a response letter and ACT NOW on the board
- [ ] Test: Stage-2 tender links to stage-1 and adds pricing sections

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-059: <title>` with this FR's checklist ticked and status set to DONE

##### FR-060: Linked tenders and lots


**Status:** TODO · **Release:** R2 · **Blueprint:** §8.6, §10.6 · **Depends on:** FR-015, FR-020 · **Go-live check:** A21


EOI→RFP and re-advertised links with "what changed"; lots detected with per-lot verdict and score.


*Tests to write first (TDD):*

- [ ] Test: RFP from same PE with similar title within 12 months links to its EOI
- [ ] Test: Re-advertised tender shows the requirement differences
- [ ] Test: Lot-tagged requirements give one verdict per lot

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-060: <title>` with this FR's checklist ticked and status set to DONE

##### FR-061: Donor-funded tenders and document fees


**Status:** TODO · **Release:** R2 · **Blueprint:** §9.7.4, §13.7 · **Depends on:** FR-020, FR-025 · **Go-live check:** A39


Detects donor funding and loads the donor checklist; captures tender document fees and payment instructions.


*Tests to write first (TDD):*

- [ ] Test: World Bank-style reference/notice → `DONOR: World Bank` label
- [ ] Test: Donor checklist items appear in the checklist section
- [ ] Test: `tender_fee` > 0 shown next to tender security with citation

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-061: <title>` with this FR's checklist ticked and status set to DONE

##### FR-062: Submitted bids and changes after submission


**Status:** TODO · **Release:** R2 · **Blueprint:** §8.4, §15.8 (steps 1–3, 5a) · **Depends on:** FR-015, FR-043, FR-079 · **Go-live check:** A37


`/submitted` marks a bid; submitted tenders monitored until closing; addenda trigger ⚠ CHANGED AFTER SUBMISSION until `/ack`; opening and award tracking.


*Tests to write first (TDD):*

- [ ] Test: Addendum on a SUBMITTED tender raises the ⚠ alert with what changed
- [ ] Test: Alert stays at the top of the board until `/ack`
- [ ] Test: Opening report found after opening time is posted to the topic

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-062: <title>` with this FR's checklist ticked and status set to DONE

#### Release 3: by 28 Feb 2027

##### FR-063: Clarification letters


**Status:** TODO · **Release:** R3 · **Blueprint:** §13.8 · **Depends on:** FR-054 · **Go-live check:** —


Builds a cited clarification letter from contradictions, low-confidence items and missing information; reminder before the deadline.


*Tests to write first (TDD):*

- [ ] Test: Two documents disagreeing on a threshold produce a question quoting both citations
- [ ] Test: No questions → no letter
- [ ] Test: Board shows "Clarification letter ready: send by <date>"

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-063: <title>` with this FR's checklist ticked and status set to DONE

##### FR-064: Staff capacity and bid-load clashes


**Status:** TODO · **Release:** R3 · **Blueprint:** §11.6 · **Depends on:** FR-028, FR-030 · **Go-live check:** —


Flags key-staff and weekly-capacity clashes between PURSUE tenders.


*Tests to write first (TDD):*

- [ ] Test: Same PM on two PURSUE tenders closing within 3 days → clash
- [ ] Test: Weekly load above capacity points → warning
- [ ] Test: Clash shown on board and topic; never changes decisions

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-064: <title>` with this FR's checklist ticked and status set to DONE

##### FR-065: Corrections loop


**Status:** TODO · **Release:** R3 · **Blueprint:** §15.7 · **Depends on:** FR-043, FR-020 · **Go-live check:** —


"Wrong?" button and sheet column; corrections applied immediately; weekly pattern review; corrected tenders join the evaluation set.


*Tests to write first (TDD):*

- [ ] Test: Correction regenerates the draft as a new version
- [ ] Test: Correction stored with type, old and new value
- [ ] Test: Corrected tender added to the evaluation set

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-065: <title>` with this FR's checklist ticked and status set to DONE

##### FR-066: Outcomes and post-award follow-up


**Status:** TODO · **Release:** R3 · **Blueprint:** §15.4, §15.8 (steps 4–6) · **Depends on:** FR-062 · **Go-live check:** —


Records results and result letters; review-window countdown (14 days, s.167); win follow-ups.


*Tests to write first (TDD):*

- [ ] Test: Uploaded result letter yields stage reached and reason
- [ ] Test: Loss starts a 14-day review countdown with reminders
- [ ] Test: Win creates performance-security and signing reminders

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-066: <title>` with this FR's checklist ticked and status set to DONE

##### FR-067: Score calibration from results


**Status:** TODO · **Release:** R3 · **Blueprint:** §11.9.3 · **Depends on:** FR-066, FR-030 · **Go-live check:** —


Compares estimated and actual technical scores and adjusts the assumed share for subjective criteria.


*Tests to write first (TDD):*

- [ ] Test: Three outcomes averaging 60% on methodology move the assumed share towards 60%
- [ ] Test: Adjustment is logged and reversible

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-067: <title>` with this FR's checklist ticked and status set to DONE

##### FR-068: Monthly management report


**Status:** TODO · **Release:** R3 · **Blueprint:** §17.5 · **Depends on:** FR-066, FR-047 · **Go-live check:** —


One-page monthly report: pipeline, results, value won, effort saved, readiness, quality, costs, next month.


*Tests to write first (TDD):*

- [ ] Test: All sections in §17.5 populated from fixtures
- [ ] Test: Sent on the first working day of the month (holiday-aware)

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-068: <title>` with this FR's checklist ticked and status set to DONE

##### FR-069: Missed-tender audit (manual + automatic)


**Status:** TODO · **Release:** R3 · **Blueprint:** §17.4 · **Depends on:** FR-017, FR-043 · **Go-live check:** —


`/audit add` and monthly report of found/missed/misclassified; automatic broad-keyword cross-check of possible misses.


*Tests to write first (TDD):*

- [ ] Test: Manually added tender not found by the bot → MISSED with a reason
- [ ] Test: Missed open tender is processed immediately
- [ ] Test: Miss rate included in the management report

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-069: <title>` with this FR's checklist ticked and status set to DONE

##### FR-070: WhatsApp channel (optional)


**Status:** TODO · **Release:** R3 · **Blueprint:** §14.2 · **Depends on:** FR-032 · **Go-live check:** —


Utility template with document header, webhook with signature check, opt-in records; switched on by configuration.


*Tests to write first (TDD):*

- [ ] Test: Webhook rejects requests with a wrong `X-Hub-Signature-256`
- [ ] Test: Template payload contains the document header and variables
- [ ] Test: Channel disabled → no WhatsApp calls

*Definition of done:*

- [ ] **Red:** all tests above written first and failing for the right reason
- [ ] **Green:** minimum implementation makes every test above pass
- [ ] **Regression:** full test suite passes; coverage of new code ≥ 85%
- [ ] **Refactor:** code cleaned up; `ruff` and `mypy` clean; tests still green
- [ ] **Acceptance:** linked go-live check demonstrated and recorded (if listed)
- [ ] **Docs/config:** settings, runbook or README updated where behaviour changed
- [ ] **Commit:** local commit `FR-070: <title>` with this FR's checklist ticked and status set to DONE

---

*End of document.*
