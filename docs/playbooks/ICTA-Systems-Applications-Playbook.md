# Playbook: delivering a government system under ICTA.6.003:2023

A reusable guide for any project governed by Kenya's **Government ICT Standard ICTA.6.003:2023, Systems & Applications Standard**. It takes a project from receiving the approved Detail Design ("blueprint") to closure. It condenses four source files (the Standard, the course and the two workbooks), cross-references three companion ICTA documents (GIF, GEA and the Information Security Standard; see §4.9), maps the 33 further Kenyan standards, laws and regulator guidance in `Kenya-Standards/` to build obligations with clause and page citations (see §4.10), and records the project tooling setup, so the next project can start from here.

> **Edition check (2026-12-03):** ICTA.6.003:2023, Third Edition, is still the latest edition. It was approved 3 May 2023, effective 1 July 2023, and is due for review "after 3 years". ICTA's standards page (https://icta.go.ke/standards) lists only "Systems & Applications Standard 2023". The file served at https://icta.go.ke/downloads/67/file is byte-identical to the copy used here (SHA-256 `b16a1e2c389f60ed1b4ae469fe64e4d67904f1a0fc77e01965174e580bff8341`). The review date has passed (July 2026), so **re-check icta.go.ke/standards at the start of every new project**. The site already lists 2025 and 2026 editions of other standards, so a new edition could appear at any time.

> **Category playbooks.** Once the blueprint (D-05) is approved, building follows the playbook for the project's category:
>
> | # | Category | Stands alone? | Playbook |
> |---|---|---|---|
> | 1 | Mobile app | No: needs a backend (3) or is part of (4) | [PLAYBOOK-1-Mobile-App.md](PLAYBOOK-1-Mobile-App.md) |
> | 2 | Web frontend | No: needs a backend (3) or is part of (4) | [PLAYBOOK-2-Web-Frontend.md](PLAYBOOK-2-Web-Frontend.md) |
> | 3 | Web backend | Yes | [PLAYBOOK-3-Web-Backend.md](PLAYBOOK-3-Web-Backend.md) |
> | 4 | Full stack | Yes | [PLAYBOOK-4-Full-Stack.md](PLAYBOOK-4-Full-Stack.md), which integrates 1–3 |
> | 5 | Desktop app (Windows, macOS, Linux) | Depends: yes if all data stays on the device; otherwise it needs a backend (3) or is part of (4) | [PLAYBOOK-5-Desktop-App.md](PLAYBOOK-5-Desktop-App.md). Its Gate 0 records whether the app stands alone (Mode A) or names its backend (Mode B). Sources: `Desktop-Standards/` and the Windows set in `FullStack-Standards/Development/AspNetCore-Blazor-Desktop/` |
> | 6 | ERP (configuring, extending or building on SAP, Zoho, Dynamics 365 Business Central, Odoo, Oracle or similar) | Yes: the ERP platform supplies its own backend, screens and database. Systems that only **integrate** with an ERP stay in category 3 or 4 | [PLAYBOOK-6-ERP.md](PLAYBOOK-6-ERP.md). Its Gate 0 names the platform and records what is configured and what is custom-built. Sources: the ICTA ERP Systems Standard 2026 [ERP] (§4.10) and `ERP-Standards/` |
> | 7 | Data and analytics (data warehouses and lakes, statistical and BI dashboards, data-sharing hubs, master-data and metadata registries, AI/ML models) | Yes, when the main product is the data itself. A data layer **inside** an application (its own database and reports) stays in category 3 or 4 and uses the category 7 standards for that layer | [PLAYBOOK-7-Data-Analytics.md](PLAYBOOK-7-Data-Analytics.md) (written 2026-12-09). Its standards playbook, [PLAYBOOK-7S-Data-Analytics-Standards.md](PLAYBOOK-7S-Data-Analytics-Standards.md), was written on 2026-12-09; its development playbook, [PLAYBOOK-7D-Data-Analytics-Development.md](PLAYBOOK-7D-Data-Analytics-Development.md), was written on 2026-12-09 (development stacks: Python, dbt/SQL with PostgreSQL, Power BI; local sources in `Data-Analytics-Standards/Development/`), to be read with [DPA], [DSC] and [GN-AI] (§4.10) |
>
> **Shared geospatial set (not a category).** Maps, locations and spatial data can appear in any category: a map screen in a mobile app, map services from a backend, spatial layers in a dashboard. Whichever category uses them applies `Geospatial-Standards/` (OGC services and APIs, GeoJSON, GeoPackage, coordinate reference systems, ISO geographic metadata through INSPIRE; development stacks PostGIS, GeoServer, MapLibre), the same way accessibility applies everywhere. Location data about an identifiable person is personal data under [DPA]. Record the coordinate reference system in the design (D-04). Kenya has no published national spatial data infrastructure policy, so confirm the national geodetic reference frame (KENREF) with the Survey of Kenya. Certifications for GIS staff, OGC product conformance and Kenyan surveyor licensing: `Certifications/Geospatial-Certifications.md`. **Standards playbook:** [`PLAYBOOK-GEO-S-Geospatial-Standards.md`](PLAYBOOK-GEO-S-Geospatial-Standards.md) pins the geospatial standards with version and level and sets the `GEO-…` requirements (SDI and governance, coordinate reference systems, formats, services and APIs, metadata, location privacy, map-service security, map accessibility) and the pre-release checklist for publishing a map service, including OGC compliance testing. **Development playbook:** [`PLAYBOOK-GEO-D-Geospatial-Development.md`](PLAYBOOK-GEO-D-Geospatial-Development.md) (written 2026-12-09) sets the coding rules for PostGIS, GeoServer and MapLibre, cites the `GEO-…` IDs each rule enforces, and says where it plugs into each category's development playbook.
>
> This master playbook stays the reference for the 58 documents, the Standard's provisions and Annex 9. The category playbooks turn it into build instructions.
>
> **Reading order before any code is written.** Every project team reads four documents, in this order. Each one builds on the one before it and does not repeat it:
>
> | Order | Document | It answers | Source material |
> |---|---|---|---|
> | 1 | This master playbook | What the Kenyan government requires overall: the Standard, the 58 documents, ICTA companion documents and Kenyan law | Root PDFs, `Kenya-Standards/` |
> | 2 | The category playbook (`PLAYBOOK-n-…`) | How this kind of system is delivered under the Standard: gates, contract, release, which D-documents to produce | The Standard and the course |
> | 3 | The category **standards playbook** (`PLAYBOOK-nS-…`) | Which international and platform-owner rules the product must meet, whichever framework is used (for example OWASP verification levels, WCAG 2.2 AA, store policies, NIST guidance), with the evidence for each | The category's `X-Standards/` folder |
> | 4 | The category **development playbook** (`PLAYBOOK-nD-…`) | How the code is written in the chosen framework: structure, style, linting, security, testing, signing and release | The category's `X-Standards/Development/` folder |
>
> Development starts only after all four have been read. If they conflict, the higher row wins, and a departure needs a decision record (D-17 or D-18). **Status (2026-12-09):** `PLAYBOOK-1S-Mobile-Standards.md` (Mobile standards), `PLAYBOOK-1D-Mobile-Development.md` (Mobile development), `PLAYBOOK-2S-Web-Frontend-Standards.md` (Web frontend standards), `PLAYBOOK-2D-Web-Frontend-Development.md` (Web frontend development), `PLAYBOOK-3S-Web-Backend-Standards.md` (Web backend standards), `PLAYBOOK-3D-Web-Backend-Development.md` (Web backend development), `PLAYBOOK-4S-Full-Stack-Standards.md` (Full stack standards) and `PLAYBOOK-4D-Full-Stack-Development.md` (Full stack development) are written, so categories 1 to 4 each have their category, standards and development playbooks. Category 5 has its category playbook, `PLAYBOOK-5-Desktop-App.md`, its standards playbook, `PLAYBOOK-5S-Desktop-Standards.md`, and its development playbook, `PLAYBOOK-5D-Desktop-Development.md` (all written on 2026-12-09), so categories 1 to 5 each have all three. Category 6 has its category playbook, `PLAYBOOK-6-ERP.md`, its standards playbook, `PLAYBOOK-6S-ERP-Standards.md`, and its development playbook, `PLAYBOOK-6D-ERP-Development.md` (all written on 2026-12-09), so categories 1 to 6 each have all three. Category 7 has its category playbook, `PLAYBOOK-7-Data-Analytics.md`, its standards playbook, `PLAYBOOK-7S-Data-Analytics-Standards.md`, and its development playbook, `PLAYBOOK-7D-Data-Analytics-Development.md` (all written on 2026-12-09), so categories 1 to 7 each have all three. The shared geospatial pair is also written: the standards playbook `PLAYBOOK-GEO-S-Geospatial-Standards.md` and the development playbook `PLAYBOOK-GEO-D-Geospatial-Development.md` (both 2026-12-09). Every planned file now exists (categories 1 to 7, each with its standards and development playbooks, plus GEO-S and GEO-D), and the work queue in `HANDOVER.md` is complete. Each folder's `SOURCES.md` lists the documents behind each file.

---

## 1. Source files (keep them in the project root)

| File | What it is | How to use it |
|---|---|---|
| `Systems & Applications Standard 2023.pdf` | The Standard (154 pp). Primary authority. | Cite PDF page numbers. Where it says *must/shall* the item is required; *should* means guideline. |
| `SYSTEMS AND APPLICATIONS STANDARD COURSE.pdf` | The training course for the Standard (72 pp). Both workbooks cite it as "Course p.x" (PDF pages). | Explains and simplifies the Standard; summarised in §4.8. Where the course and the Standard differ, the Standard governs. |
| `Documentation_Tracker.xlsx` | One row per required document or record (58 rows, D-01 to D-58): owner, approver, due date, status, evidence. | The working list. **Ships blank:** all 58 rows start at *Not started* and no milestone dates are set. Enter the dates on **Settings**; due dates are calculated. |
| `Document_Specifications.xlsx` | For each of the 58 documents: a **Spec** sheet, a **Template** sheet and working sheets (registers, logs, matrices). | How to write each document. Generic, so it works for any project. |
| `Government Interoperability Framework GIF 2025.pdf` | ICTA GIF:001:2025, 3rd ed. (201 pp) | API-first, OpenAPI 3.x, TLS 1.3, OAuth2/OIDC, integration patterns, API lifecycle and catalogue, data classification, security patterns, standards catalogue (incl. KS 2952). Cited as "GIF p.x" (PDF pages). |
| `Government Enterprise Architecture GEA 2025.pdf` | ICTA GEA:001:2025, 3rd ed. (279 pp) | Architecture principles, application and technology architecture (mobile-first, shared platforms first, data residency in Kenya). Cited as "GEA p.x" (printed pages). |
| `Information Security Standard 2023.pdf` | ICTA-3.003:2023 (56 pp) | Secure development (§7), private cloud with no multi-tenancy (§7.3.9), API security (§10.4), access, logging (§11), cryptography (§12). Cited as "InfoSec x.y". |
| `Kenya-Standards/` (33 PDFs in `ICTA/`, `CA/`, `ODPC/`, `NC4/`, `Laws/`) | 10 more ICTA standards (Cloud, Data Centre, Networks, ERM, ERMS, Digitization, ERP 2026, IT Governance, Human Capital, KS 2952), the KICA and its Consumer Protection Regulations, the CA Child Online Protection guidelines, the Computer Misuse and Cybercrimes Act, the Access to Information Act and Regulations, the Data Protection Act and its 3 Regulations, and 13 ODPC codes and guidance notes | Build obligations with clause and PDF-page citations in **§4.10**. Citation keys (CLOUD, ERP, DPA, DPGR, CMCA, …) are defined in §4.10.1. |

**Tracker sheets:** Read Me · Tracker · Settings (milestone dates and drop-down lists) · Summary (formula-driven progress by phase).
**Tracker columns:** ID, Phase, Document, Key contents, Source, Requirement level, Why it matters, Owner, Reviewer/approver, Milestone anchor, Offset (days), Due date, Status, Date completed, Evidence location, Comments, Days to due, Flag.
**Requirement levels:** *Required* (must/shall) · *Required (High Risk)* · *Guideline* (should) · *If applicable* (mark *Not applicable* and give a reason).
**Statuses:** Not started · In progress · In review · Approved / signed off · Blocked · Not applicable.
**Flags:** Overdue · Due soon (≤14 days) · On track · Set date · Recurring · Done · N/A.
**Colours:** blue text = editable · yellow fill = milestone dates to enter · black = formulas.

**Spec sheet layout (the same for all 58):** A Identity · B Purpose · C What the Standard and course require · D Good practice [PRACTICE] · E Format · F Section-by-section content · G Roles · H How it is used later · I Scaling by project type · J Quality checklist · K Common mistakes · L Worked example (fictitious) · M Decisions needed · N Approval.
**Tags:** [STD] the Standard · [COURSE] course material · [PRACTICE] recognised good practice · [LAW] legislation to check. Levels in section tables: S-Req, S-Rec, S-Out, P.
**Sources sheet:** 43 references (S-01 to S-43) back the [PRACTICE] and [LAW] tags. Examples: PRINCE2, HM Treasury Five Case Model, TELOS, ISO/IEC/IEEE 29148, 42010, arc42, IEEE 1016, ISO 21502, ITIL 4, IIA GTAG 12, OWASP ASVS/MASVS, the Kenya Data Protection Act 2019 and Regulations 2021, ISO/IEC/IEEE 29119, Keep a Changelog/SemVer, Twelve-Factor/CWE-798, ISTQB, IEEE 1028, ISO/IEC 11179, Pact, IEEE 828, NIST 800-53 AC-2/AC-6, OpenChain/SPDX, the Google SRE book, ISO/IEC 25010, DORA, ISO/IEC 27001 §9.2, ISO/IEC/IEEE 14764, and the Kenya PFM (Public Investment Management) Regulations 2022.

---

## 2. Milestones (enter dates on the tracker's Settings sheet)

| Milestone | Meaning |
|---|---|
| Build start (Detail Design approved) | Approved blueprint received; coding starts |
| Build and unit testing complete | Project Leader approves readiness for System Testing |
| System testing start | System and integrated testing begins |
| UAT start | User acceptance testing begins |
| UAT sign-off and release authorization | UAT signed off; formal authorization that the Standards are met |
| Go-live | Release to production |
| Stabilization period ends | End of support for in-scope fixes (Standard: about 4 weeks for large projects, 1–2 weeks for small; course: 2–6 weeks) |
| Project closure | Closure meeting and signed completion report |
| Recurring / as raised | Logs and reports with no single date |

Due date = milestone date + offset (a negative offset means before the milestone).

---

## 3. The 58 documents (D-01 to D-58)

Generated from the tracker. Owners and approvers are default roles; replace them with names.

#### 0. Baseline inputs

| ID | Document | Level | Owner → Approver | Anchor (offset days) | Source | Spec sheets |
|---|---|---|---|---|---|---|
| D-01 | Project initiation documentation and business case | Required | Project Sponsor → Accounting Officer | Build start (Detail Design approved) (0) | Std 6.3.1.21(a)(i), p.19; Course pp.25, 37 | D-01 Spec; D-01 Template |
| D-02 | Feasibility study (or Feasibility Determination Record if no full study is needed) | Required | Project Leader → Project Sponsor | Build start (Detail Design approved) (0) | Std 6.3.1.21(a)(ii), p.19; Course pp.25, 37 | D-02 Spec; D-02 Template |
| D-03 | Requirements Definition Document, signed off | Required | Business Systems Analyst (BSA) → Project Sponsor; Head of ICT; Internal Audit / QA; Functional Office (user group) | Build start (Detail Design approved) (0) | Std 6.3.1.21(a)(iii), p.19; Annex 6 | D-03 Spec; D-03 Template; D-03 Req Register; D-03 Tables |
| D-04 | General (High-Level) Design document, signed off | Required | Application Architect → Head of ICT; Internal Audit / QA; Functional Office (user group) | Build start (Detail Design approved) (0) | Std 6.3.1.21(a)(iv), p.19; Annex 6, pp.86-91 | D-04 Spec; D-04 Template; D-04 Tables; D-04 Data Elements |
| D-05 | Detail Design document (the blueprint), approved | Required | Application Architect → Project Leader; Functional Office (user group) for formal acceptance | Build start (Detail Design approved) (0) | Std 6.3.1.21(a)(iv), p.19; Annex 6, pp.88-91 | D-05 Spec; D-05 Template; D-05 Tables; D-05 Program Specs; D-05 Interface Spec |

#### 1. Throughout the project

| ID | Document | Level | Owner → Approver | Anchor (offset days) | Source | Spec sheets |
|---|---|---|---|---|---|---|
| D-06 | Project Plan (kept up to date) | Required | Project Leader → Project Sponsor | Recurring / as raised (0) | Std 6.3.1.1, p.13; 6.3.1.2 | D-06 Spec; D-06 Template; D-06 Plan; D-06 Staff Time; D-06 Tables |
| D-07 | Project status reports | Required | Project Leader → Accounting Officer | Recurring / as raised (0) | Std 6.3.1.4, p.14 | D-07 Spec; D-07 Report Form; D-07 Report Log |
| D-08 | Change request register and approvals | Required | Project Leader → Software Change Management Committee (SCMC) | Recurring / as raised (0) | Std 6.3.1.31, p.25; 6.3.1.28, p.23 | D-08 Spec; D-08 RFC Form; D-08 Register; D-08 SCMC Log |
| D-09 | Internal Audit review records | Guideline | Internal Audit / QA → Head of ICT | Recurring / as raised (0) | Std 6.3.1.8, p.15 | D-09 Spec; D-09 Template; D-09 Review Log; D-09 Findings; D-09 Audit Trace |
| D-10 | Security and privacy verification record | Required | Business Systems Analyst (BSA) → Internal Audit / QA | UAT sign-off and release authorization (-7) | Std Annex 9, p.139; 6.3.1.27 | D-10 Spec; D-10 Template; D-10 Verification; D-10 Role Tests; D-10 Privacy; D-10 Scans |

#### 2. Build (coding and unit testing)

| ID | Document | Level | Owner → Approver | Anchor (offset days) | Source | Spec sheets |
|---|---|---|---|---|---|---|
| D-11 | Test scripts written during build | Required | Business Systems Analyst (BSA) → Project Leader | Build and unit testing complete (-14) | Std Annex 9 lifecycle table, p.151; 6.3.1.28, p.23 | D-11 Spec; D-11 Template; D-11 Script Register; D-11 Script Form; D-11 Test Data; D-11 Coverage |
| D-12 | Code module headers and change control lists | Required | Application Developer(s) → Team Lead | Build and unit testing complete (0) | Std Annex 9, p.142; checklist p.147 | D-12 Spec; D-12 Template; D-12 Header Template; D-12 Module Register; D-12 Change Entries |
| D-13 | In-line comments (variables and complex logic) | Required | Application Developer(s) → Team Lead | Build and unit testing complete (0) | Std Annex 9, p.142; Annex 6 Systems Manual guidance, p.99 | D-13 Spec; D-13 Template; D-13 Comment Review |
| D-14 | Hard-coding approval record | Required | Application Developer(s) → Business Systems Analyst (BSA) | Build and unit testing complete (0) | Std Annex 9, p.142 | D-14 Spec; D-14 Template; D-14 Register |
| D-15 | Unit test documentation and results | Required | Application Developer(s) → Team Lead | Build and unit testing complete (0) | Std Annex 9, pp.142, 147; lifecycle table p.151; Course pp.26-27, 39-40 | D-15 Spec; D-15 Template; D-15 Results Log |
| D-16 | Code walkthrough records | Required | Team Lead → Business Systems Analyst (BSA) | Build and unit testing complete (0) | Std Annex 9, p.142 | D-16 Spec; D-16 Template; D-16 Log; D-16 Checklist |
| D-17 | Client-side coding approval | If applicable | Application Architect → Business Systems Analyst (BSA) | Build start (Detail Design approved) (0) | Std Annex 9, p.141 | D-17 Spec; D-17 Template; D-17 Approvals |
| D-18 | Coding-standards deviation decision | If applicable | Head of ICT → Internal Audit / QA | Build start (Detail Design approved) (0) | Std Annex 9, pp.141-142 | D-18 Spec; D-18 Template; D-18 Register |
| D-19 | Help and technical documentation updated with each change | Required | Application Developer(s) → Business Systems Analyst (BSA) | Build and unit testing complete (0) | Std Annex 9, p.142 | D-19 Spec; D-19 Template; D-19 Update Log; D-19 Inventory |
| D-20 | Data element list / data dictionary (updated) | Required | Business Systems Analyst (BSA) → Application Architect | Build and unit testing complete (0) | Std Annex 6, pp.88-90; user documentation, p.102 | D-20 Spec; D-20 Template; D-20 Dictionary |
| D-21 | Updated system test plan | Required | Business Systems Analyst (BSA) → Project Leader | Build and unit testing complete (0) | Std Annex 9 lifecycle table, p.151; Annex 6, p.92 | D-21 Spec; D-21 Template; D-21 Plan Changes |
| D-22 | Preliminary implementation plan | Required | Project Leader → Project Sponsor | Build and unit testing complete (0) | Std Annex 9 lifecycle table, p.151 | D-22 Spec; D-22 Template; D-22 Task Outline |
| D-23 | Programming and testing review and approval | Required | Project Leader → Application Architect (advice) | Build and unit testing complete (0) | Std Annex 6, p.91 | D-23 Spec; D-23 Template; D-23 Readiness Checklist |

#### 3. Testing (system, integrated, UAT, pilot)

| ID | Document | Level | Owner → Approver | Anchor (offset days) | Source | Spec sheets |
|---|---|---|---|---|---|---|
| D-24 | Test cases and procedures per requirement, with traceability matrix | Required | Business Systems Analyst (BSA) → Project Leader | System testing start (-7) | Std 6.3.1.28(b), p.23; Course p.29 | D-24 Spec; D-24 Template; D-24 Matrix |
| D-25 | System test plan and test criteria (final) | Required | Business Systems Analyst (BSA) → Project Leader | System testing start (-7) | Std 6.3.1.28(c), p.23; Annex 6, p.92; Course pp.29, 41-42 | D-25 Spec; D-25 Template; D-25 Criteria |
| D-26 | System test reports and defect/error report | Required | Team Lead → Business Systems Analyst (BSA) | UAT start (-3) | Std 6.3.1.28(c), p.23; Annex 9, p.143 | D-26 Spec; D-26 Template; D-26 Defects; D-26 Cycle Reports |
| D-27 | Integrated systems test results | Required | Team Lead → Business Systems Analyst (BSA) | UAT start (-3) | Std Annex 9 lifecycle table, p.151 | D-27 Spec; D-27 Template; D-27 Scenarios |
| D-28 | Interface test plan and results | If applicable | Team Lead → Application Architect | UAT start (-7) | Std Annex 6, p.93 | D-28 Spec; D-28 Template; D-28 Interface Tests |
| D-29 | Conversion and parallel test plans and results | If applicable | Business Systems Analyst (BSA) → Functional Office (user group) | UAT start (-7) | Std Annex 6, pp.92-93 | D-29 Spec; D-29 Template; D-29 Reconciliation; D-29 Parallel |
| D-30 | UAT plan | Required | Business Systems Analyst (BSA) → Project Leader | UAT start (-14) | Std Annex 9, p.143; Annex 6, p.93 | D-30 Spec; D-30 Template; D-30 Participants |
| D-31 | UAT test scripts with results (test logs) | Required | Functional Office (user group) → Business Systems Analyst (BSA) | UAT sign-off and release authorization (0) | Std Annex 9 lifecycle table, p.151; Annex 9, p.143 | D-31 Spec; D-31 Template; D-31 UAT Log |
| D-32 | UAT issues log and summary report | Required | Business Systems Analyst (BSA) → System Owner | UAT sign-off and release authorization (0) | Std Annex 9, p.143 | D-32 Spec; D-32 Template; D-32 Issues |
| D-33 | Pilot plan and results | Required | Project Leader → System Owner | Go-live (-14) | Std Annex 9 lifecycle table, p.151 | D-33 Spec; D-33 Template; D-33 Measures |
| D-34 | Testing baseline and phase sign-off | Required | Project Leader → System Owner | UAT sign-off and release authorization (0) | Std 6.3.1.28(d), p.23; Course pp.29, 42 | D-34 Spec; D-34 Template; D-34 Inventory |
| D-35 | Written Sponsor and User Group approval of test results | Required | Project Sponsor → Functional Office (user group) | UAT sign-off and release authorization (0) | Std Annex 9 lifecycle table, p.151 | D-35 Spec; D-35 Template; D-35 Approval Form |
| D-36 | Formal authorization that the Standards have been met | Required | Project Leader → Head of ICT | UAT sign-off and release authorization (0) | Std Annex 9, p.139 | D-36 Spec; D-36 Template; D-36 Authorization |

#### 4. Implementation and training

| ID | Document | Level | Owner → Approver | Anchor (offset days) | Source | Spec sheets |
|---|---|---|---|---|---|---|
| D-37 | Final implementation plan | Required | Project Leader → Project Sponsor | UAT sign-off and release authorization (0) | Std Annex 6, pp.93-94; Annex 9, pp.143-144; Course pp.70-71 | D-37 Spec; D-37 Template; D-37 Cutover Plan |
| D-38 | Communication plan | Required | Project Leader → System Owner | Go-live (-21) | Std Annex 9, p.143; Course p.70 | D-38 Spec; D-38 Template; D-38 Matrix |
| D-39 | Training plan | Required | Training Lead → Functional Office (user group) | Go-live (-30) | Std Annex 6, p.94; 6.3.1.36, p.26; Annex 9 lifecycle table, p.151 | D-39 Spec; D-39 Template; D-39 Schedule |
| D-40 | User documentation | If applicable | Business Systems Analyst (BSA) → System Owner | Go-live (-14) | Std Annex 6, pp.94, 101-103 | D-40 Spec; D-40 Template; D-40 Contents Check |
| D-41 | Systems Manual | If applicable | Application Developer(s) → Application Architect | Go-live (-14) | Std Annex 6, pp.99-101 | D-41 Spec; D-41 Template; D-41 Contents Check |
| D-42 | Operations Manual | If applicable | Application Developer(s) → ICT Operations | Go-live (-14) | Std Annex 6, pp.94-99 | D-42 Spec; D-42 Template; D-42 Job Register |
| D-43 | Transition documentation and handover to Operations | Required | Team Lead → ICT Operations | Go-live (-7) | Std 6.3.1.37, p.26; Annex 9, pp.144, 146 | D-43 Spec; D-43 Template; D-43 Handover Checklist |
| D-44 | Data conversion and load verification record | If applicable | Business Systems Analyst (BSA) → Functional Office (user group) | Go-live (0) | Std Annex 6, pp.92-94; Annex 9, p.144 | D-44 Spec; D-44 Template; D-44 Load Verification |
| D-45 | User accounts and authorization setup record | Required | ICT Operations → System Owner | Go-live (-3) | Std Annex 6, p.94 | D-45 Spec; D-45 Template; D-45 Accounts |
| D-46 | Training delivery evidence | Required | Training Lead → Project Leader | Go-live (-3) | Std 6.3.1.21(a)(vi), p.19; 6.3.1.36, p.26 | D-46 Spec; D-46 Template; D-46 Attendance |
| D-47 | Stakeholder notification and announcements | Required | Project Leader → System Owner | Go-live (-7) | Std Annex 6, p.94; Annex 9 lifecycle table, p.151 | D-47 Spec; D-47 Template; D-47 Announcements |
| D-48 | Go-live decision record | Guideline | Project Leader → System Owner | Go-live (-1) | Std Annex 9, p.144 | D-48 Spec; D-48 Template; D-48 Decision Form |
| D-49 | Software licences and service level agreements | If applicable | Head of ICT → Accounting Officer | Go-live (-7) | Std 6.3.1.32, p.25 | D-49 Spec; D-49 Template; D-49 Register |
| D-50 | Certificate of completion | Required | Project Leader → Project Sponsor | Stabilization period ends (0) | Std 6.3.1.21(a)(viii), p.19; Course pp.25, 37 | D-50 Spec; D-50 Template; D-50 Certificate |
| D-51 | Systems and Applications Register entry | Required | Head of ICT → Accounting Officer | Go-live (7) | Std 6.3.1.30, p.23 | D-51 Spec; D-51 Template; D-51 Register Entry |

#### 5. Post-implementation and closure

| ID | Document | Level | Owner → Approver | Anchor (offset days) | Source | Spec sheets |
|---|---|---|---|---|---|---|
| D-52 | Issues and resolution log | Required | Project Leader → System Owner | Stabilization period ends (0) | Std Annex 9, p.145; Course pp.70-71 | D-52 Spec; D-52 Template; D-52 Issues |
| D-53 | Stabilization report | Guideline | Project Leader → Project Sponsor | Stabilization period ends (0) | Std Annex 9, pp.144-145; Course pp.70-71 | D-53 Spec; D-53 Template; D-53 Weekly Summary |
| D-54 | Post-implementation review report | Required | Project Leader → Head of ICT | Project closure (-7) | Std Annex 6, pp.103-104; Annex 9, p.139 | D-54 Spec; D-54 Template; D-54 Findings |
| D-55 | Project closure report and signed completion report | Required | Project Leader → Project Sponsor | Project closure (0) | Std Annex 9, p.145 | D-55 Spec; D-55 Template; D-55 Lessons |
| D-56 | Written sponsor approval, KPIs and periodic review plan | Guideline | Project Sponsor → Accounting Officer | Project closure (0) | Std Annex 9 lifecycle table, p.152 | D-56 Spec; D-56 Template; D-56 KPIs |
| D-57 | Annual security audit evidence | Required | Head of ICT → Internal Audit / QA | Recurring / as raised (0) | Std 6.3.1.35, p.26 | D-57 Spec; D-57 Template; D-57 Findings |
| D-58 | Annual maintenance report | Required | Head of ICT → Accounting Officer | Recurring / as raised (0) | Std 6.3.1.34(c), p.25 | D-58 Spec; D-58 Template; D-58 Maintenance Log |


**Notes carried over from the tracker:**
- D-02: by the Standard's sequence (pp.20, 81) this follows D-03. A full feasibility study is needed only when there are significantly different options or on the Purchase Track; otherwise record the determination.
- D-04: Traditional Track only (p.86). Its outputs are the General Design, an updated Project Plan and the data element list. On small projects it may be combined with the Detail Design.
- D-08: the Software Change Management Committee (SCMC) approves every change except vendor patches. Keep the register from the first baseline and never delete rows.
- D-09: Internal Audit involvement is a *should* (6.3.1.8). Treat it as required for High Risk systems and record a reason if Internal Audit declines. Internal Audit gives feedback; it does not certify the design.
- D-12: every change entry cites an approved D-08 change ID. Version-control history does **not** replace the in-module change list.
- D-35: the "approval template" the Standard mentions is not in these files; request it from ICTA.
- D-33: if no pilot is run, remove it from scope with a recorded reason.

---

## 4. What the Standard says (key provisions, with PDF page numbers)

### 4.1 Scope and classification (pp.6–7)
- It applies to central government, counties, constitutional commissions and state corporations, whether development is done in-house or by a vendor. What triggers it is the nature of the application, not who builds it.
- **High risk**: failure could cause a major failure of essential functions, a significant loss of funds, or legal exposure.
- **Small/less complex system**: under 1 year of staff effort or under KSh 15M. **Small maintenance**: under 1 month or under KSh 1.5M.

### 4.2 Project management (6.3.1, pp.13–19)
- A project plan is required and kept up to date (6.3.1.1). Staff time estimates are due by the end of Requirements Definition (6.3.1.2).
- Scope is set early and the Project Leader is its custodian (6.3.1.3).
- Status reports go from the Project Leader to the Accounting Officer, covering: work done, milestones and date changes, issues, and remaining tasks with staff estimates. The Accounting Officer retains them (6.3.1.4).
- Define the legal framework (6.3.1.5) and roles, with a single owner/sponsor and an agreed change procedure (6.3.1.6).
- Larger projects need a Steering Committee and an appointed Project Leader (6.3.1.7). Internal Audit is involved for high-risk systems (6.3.1.8).
- Requirements must cover functions, business, organisational, user, safety, security, information, privacy, interface, operations, maintenance, design constraints and qualification. They must be documented, and a top-level architecture is required (6.3.1.9).
- Acquisition favours open standards (6.3.1.10). Procurement must check for duplicate systems in government and use the latest version of software (6.3.1.11).
- In-house development: use a project management approach and an SDLC, a multi-skilled team and an IP agreement (6.3.1.12). Outsourced: define source-code ownership before engaging the developer (6.3.1.14).
- Leased software: the agency owns its data and the exit route must be defined (6.3.1.16).
- **Mandatory documentation for every system (6.3.1.21):** business case, feasibility study, user and technical requirements, high-level and detailed design, system testing and commissioning, evidence of training, user and technical manuals, certificate of completion.

### 4.3 Development tracks (6.3.1.22–26, pp.20–22)
| Track 1 Prototyping | Track 2 Traditional | Track 3 Vendor package |
|---|---|---|
| Small/medium systems, GUI tools, heavy user interaction, JAD/RAD | Large systems, many developers, 3GL, batch, complex logic | Buy when a package meets at least 80% of requirements |
| Proposal → System Definition → Feasibility → Prototyping → System Test → Implementation → Final Docs → PIR | Proposal → Requirements → Feasibility → General Design → Detail Design → Programming & Unit Test → System Test → Implementation → Final Docs → PIR | Proposal → RFI → Requirements → RFP → Feasibility → Vendor Contract & Installation Plan → System Test → Implementation → Final Docs → PIR |

The Project Leader recommends a track and their manager decides. Projects can combine tracks.

### 4.4 Security, testing, operations (pp.23–27)
- **Security (6.3.1.27):** critical apps are staffed by ICTA-accredited officers. Define and monitor software assurance requirements, and conform to the Information Security Standard. Clause (f) brings in **ICTA-3.003:2023** (see §4.9). The main clauses for development projects are:
  - InfoSec 5.4: security objectives in every project, with risks managed at all stages;
  - InfoSec 7.1.1–7.1.12: security requirements specified and approved; secure coding; system, acceptance, security, regression and **penetration testing**; secure source repositories; vendor-supported software; developer training; source-code escrow when the MCDA does not own the system.
- **Testing (6.3.1.28):** test every requirement, with tests, test cases (inputs, outputs, criteria) and procedures for each. **Minimum documents:** test plan, test criteria, test reports, defect/error report, change requests. After review, set a testing baseline and get formal sign-off.
- **Register (6.3.1.30):** keep an inventory of every system (name, purpose, technologies, number of users, support staff, coverage, scope, end-of-life, commercial name). Also track costs, a condition report (architecture and GEA alignment, integration, authentication, maintainability, portability, scalability, availability, performance, usability) and future business value. The government-wide counterpart is GEA's **Application Portfolio Catalog** (GEA p.133).
- **Change management (6.3.1.31):** the SCMC approves all changes except vendor patches. Small changes need a logged request and dated program changes. Large or high-risk changes go through the full phases. The SCMC also weighs the security effect, vendor consent, whether a newer version already has the feature, and who maintains the result. Document and retain all changes. InfoSec 11.13.1–11.13.10 adds detail:
  - plan, test and assess the impact of each change;
  - verify the security requirements are still met;
  - include a deployment plan and **fall-back procedures**;
  - communicate the change and update the documentation and continuity plans;
  - **retain an audit log of changes**;
  - choose test information so that test results are reliable.

  InfoSec 7.2.1 also requires all changes to go through change management.
- **Vulnerabilities, continuity and logging (InfoSec):**
  - a technical vulnerability management process with defined reaction timelines and tested patches (InfoSec 9.4.1–9.4.9);
  - a business continuity and DR plan (InfoSec 9.3.2);
  - critical systems resilient to single failures (InfoSec 9.3.3);
  - event logs protected, with privacy measures; administrators cannot erase or disable logs of their own actions (InfoSec 11.14.10–11.14.12);
  - synchronised clocks (InfoSec 11.14.13).
- **Kenyan law and the other ICTA standards add (details in §4.10.3 C–E):**
  - regular software vulnerability testing and audit trails as routine controls [DPGR r.32(g)–(k), p.19];
  - pentesting only with written authorisation [CMCA s.18(3)(a), p.20];
  - immediate revocation of leavers' access [CMCA s.41, p.30];
  - audit metadata that even administrators cannot alter [ERMS 7.14.1, p.20];
  - **two notification clocks**: attacks to NC4 within 24 hours [CMCA s.40, p.30] and personal-data breaches to the ODPC within 72 hours [DPA s.43, p.29].
- **Other duties:** licences and SLAs (6.3.1.32); patching to a vendor-supported version (6.3.1.33); a maintenance schedule and an annual maintenance report from the Head of ICT to the Accounting Officer (6.3.1.34); an annual security audit (6.3.1.35); training and knowledge transfer from vendors (6.3.1.36); transition and release strategy (6.3.1.37); and a disposal policy (6.3.1.38–41).

### 4.5 Websites and accessibility (6.5, pp.31–38), where the system has a web front end
WCAG/ARIA, consistent layout, Government branding (banner, coat of arms, official template), at most 3 sans-serif fonts, `.go.ke`/`.gov.ke` domains, UTF-8, server-side scripting preferred over client-side, alt text, captions and transcripts, labelled form fields, logical tab order, "skip navigation", no flashing content, cookie notices, privacy and copyright statements, a disclaimer, secure hosting, regular vulnerability scans, and no auto-playing media that uses up mobile data.

The companion documents add three requirements:
- **KS 2952** (Kenya Accessibility Standard for ICT Products & Services) is **mandatory** for all public digital services (GIF p.166). Use WCAG 2.2 AA as the measurable target.
- Citizen-facing applications must be **mobile-first** (GEA p.128).
- Hosting must meet InfoSec 7.3: a cloud risk assessment, a right of audit, certification reports, an exit strategy, and the **private cloud deployment model with no multi-tenancy** (7.3.9).

KS 2952 itself is now in `Kenya-Standards/ICTA/` (§4.10.3 I):
- Web conformance is WCAG 2.1 AA, and web apps include mobile web apps [KS2952 10.1, p.42].
- **Native mobile apps** fall under clause 12 [KS2952 12.1.1(e), p.60].
- Generated PDFs and reports fall under clause 11 (pp.48–60).
- An accessibility statement and accessible documentation and support are required [KS2952 13, pp.79–80].
- Public disclosures must use the "most current" WCAG and machine-readable formats [ATI-R r.9, p.6].

### 4.6 Interoperability (7.0, p.39) and integration (Annex 8, pp.131–133)
- Document data needs (Must Have / Could Have), prefer loosely coupled designs and open standards and formats, accept data from other agencies, reuse components. Annex 7 describes the Shared Government Platform (GovCloud, ESB, identity management).
- **Integration objectives:** security in transit and at rest, ruggedness, reliability, trusted endpoints, defined roles and permissions (no back doors), non-repudiation. On failure: retry X times, show an error to the user, alert or log to support.
- **API keys:** one per application (or per group of similar apps), named by use case, read-only where possible, documented securely. Store every secret securely.
- **Security:** no confidential data over insecure channels, confidentiality forms for third parties, encryption, no re-used accounts, strong passwords.
- **Methods:** REST preferred (also SOAP, RPC, ETL/SFTP, scheduled jobs). Build in logging and monitoring (volumes, timestamps, recipients). Preferred file formats: XML, delimited files.
- **GIF makes the integration rules concrete:**
  - **API-first**, with **RESTful APIs described in OpenAPI 3.x** as the primary mechanism; event-driven APIs and gRPC only for specialised workloads (GIF p.40). GIF's implementation steps name OpenAPI v3.1 and AsyncAPI 3.0 (GIF p.68).
  - **TLS 1.3** for data exchanged between MCDAs, with **OAuth2/OIDC** authentication through API gateways (GIF p.40). The standards catalogue lists TLS 1.2/1.3, JSON, RESTful APIs, OAuth 2.0/OIDC and SOA as Mandatory, and XML as Mandatory (Conditional) (GIF pp.163–164).
  - **Integrate through the Government Integration Platform (GIP).** "Bespoke, unmanaged point-to-point integrations are prohibited" (GIF p.54).
  - **Choose the pattern by use case**, not technology preference: API, trusted exchange, message queue, event streaming or ESB. ESB and event-driven patterns are allowed only at GIF maturity Level 3 (Managed) or above (GIF pp.59–62).
  - **Governance gates.** No API, message or event may be deployed without legal and organisational authorisation (a Data Sharing Agreement), semantic approval and schema registration, architecture and pattern approval, and technical and security compliance (GIF pp.57–59). **Semantic approval comes first:** no integration until the data definitions are approved (GIF p.41).
  - **API lifecycle:** design → build and secure → register and publish in the **Government API Catalogue** with documentation, SLA and sandbox → operate and monitor → review → retire (GIF pp.63–64). Existing APIs must be onboarded the same way (GIF pp.66–67).
- **InfoSec 10.4.1–10.4.10 (APIs and interoperability):**
  - validate the agreed message formats;
  - agree encryption standards with each party;
  - encrypt or hash service-account credentials;
  - **no usernames, passwords, session tokens or API keys in URLs**;
  - validate every parameter against injection;
  - error messages must not reveal backend technology;
  - authenticate and authorise every party;
  - detect, alert on and record tampering with transactions;
  - use electronic signatures for non-repudiation;
  - use message authentication codes for integrity.
- **ICTA ERP Standard 2026, Annex 3 (API Design and Security)** is ICTA's only published API rulebook. Apply it to all government APIs (§4.10.3 H):
  - resource naming;
  - `/api/v1` versioning, 6 months' deprecation notice and 12 months' support;
  - a request/response metadata envelope;
  - OAuth 2.0 with 1-hour JWTs;
  - API keys in a KMS, rotated quarterly;
  - rate limits and `X-RateLimit-*` headers;
  - mandatory log fields;
  - a standard error envelope and codes [ERP Annex 3, pp.37–42];
  - ISO code standards for reference data [ERP Annex 4, p.46].
- Every routine personal-data feed needs a **Data Sharing Agreement** with the elements in [DSC 3.5, pp.10–12]. The receiver may not match the data to identify people, and must return or destroy it on expiry [DSC 3.4, p.8].

### 4.7 Emerging technology (10.0, pp.43–48)
- **IoT:** unique passwords, MFA, a vulnerability disclosure policy (which explicitly covers *mobile application developers*), secure updates, no hard-coded credentials, and compliance with the Data Protection Act.
- **AI:** transparency, robustness, accountability, privacy, security by design.
- **Blockchain:** cost-benefit analysis, risk assessment, third-party verification.
- **The ODPC's guidance makes this concrete (§4.10.3 J):**
  - AI lifecycle controls: bias testing, an explainability review, an AI incident register [GN-AI pp.40–43];
  - generative AI: leakage testing before launch and after retraining, and telling users they are dealing with AI [GN-AI p.53];
  - **agentic AI**: an enforced action scope, human approval before irreversible actions, rollback, a tamper-evident log, prompt-injection assessment [GN-AI p.54];
  - biometrics: a mandatory DPIA [DPGR r.49(1)(c), p.26], a Kenyan serving copy [GN-BIO 10.6, p.33] and a non-biometric alternative [GN-ET p.21];
  - blockchain: reconcile immutability with the right to erasure [GN-ET pp.26–27].

### 4.8 The course material (`SYSTEMS AND APPLICATIONS STANDARD COURSE.pdf`, 72 pp)

A teaching version of the Standard, built from modules that each open with a quiz or discussion question. Several modules appear twice, once as a numbered draft and once as a cleaned-up bulleted version, so the page count overstates the content. The workbooks' "Course p.x" references were checked against this PDF and match its PDF page numbers (for example p.25 and p.37 documentation list, p.29 and p.42 testing documents, pp.70–71 implementation and stabilization).

| PDF pages | Module | Matches the Standard's |
|---|---|---|
| 1–19 | Architecture viewpoints: enterprise, information, computational, technology | Annexes 1–5 |
| 20–22 | Planning, analysis and design (project management, steering committee, Internal Audit, requirements) | 6.3.1.1–6.3.1.9 |
| 22–24, 34–36 | Acquisition: procurement, COTS, leasing, in-house and outsourced development, licences | 6.3.1.10–6.3.1.17 |
| 24–29, 37–42 | Development: general conditions, documentation list, the three tracks, security, testing | 6.3.1.18–6.3.1.28 |
| 29–33, 43–47 | Maintenance, register, change management, transition, disposal | 6.3.1.29–6.3.1.41 |
| 48–50 | Messaging, e-mail, VoIP, social media | 6.4 |
| 51–59 | Web governance, domains, design, accessibility, hosting | 6.5 |
| 60–63 | Interoperability and systems integration | 7.0, 8.0, Annexes 7–8 |
| 64–66 | Software licence management | 8.1–8.3 |
| 67–72 | General standards and the SDLC (requirements to go-live) and the checklists | 9.0, Annex 9 |

**What the course adds or states differently.** Remember the Standard governs where the two differ.
- **Programming language (p.69):** "the choice of programming language is left to the development team and MCDA ICT team to agree as long as it is not inhibitive on integrations with other systems for purposes of interoperability [and] conforms to open standards." The course's coding section leaves out Annex 9's "SQL and .NET are the standard platforms", the stored-procedure rule, DBA-only functions and triggers, the module header and change list, the hard-coding rule and the walkthrough rule. **The Standard still requires all of these.** Use p.69 as supporting evidence in the D-18 deviation decision for a non-.NET stack (see §7).
- **Architecture (pp.8–9, 16–17):** encourages component-based design with loosely coupled components, separation of presentation, business and data logic (database-independent), and a **four-tier architecture**: client, presentation, application, persistence.
- **Basic requirements for any system (pp.7–8, 15–16):** security (confidentiality, authenticity, reproducibility, Data Protection Act), reusability, flexibility, openness (well-documented interfaces), scalability (able to serve other agencies), performance (short response time), **availability: "uptime of deployed systems is maintained at 99.999%"** (with the Datacentre and Network standards), error tolerance (no crashes or uncontrolled behaviour), and updatability (updates should not always need the developer).
- **Avoid insular solutions (pp.1, 7):** a Cabinet circular of October 2015 requires agencies to work with ICTA on e-government applications to avoid duplication. Re-engineer and simplify processes before automating them.
- **Modelling (pp.12, 18):** flow charts and role models for simple processes; UML and use cases for large projects. Every process must be documented and represented technically.
- **Data exchange (pp.13, 18, 63):** systems "must adopt XML or JSON or both" for exchange. New systems should also be able to exchange XML; use XSLT for schema-to-schema transformation. Common schemas and identical data-type definitions are used throughout. The course's integration method list is JSON/SOAP web services and ETL file loads, where Annex 8 says REST is preferred.
- **Data security principles (pp.13, 18):** confidentiality, integrity, authenticity, availability (through multiplicity, distribution and error tolerance); encryption, hashing, tokenisation, key management.
- **Integration has four dimensions (p.61):** integration technology, integration architecture, semantic integration (the same concept means the same thing everywhere, or there is a translation) and user integration (uniform UI, consistent data). Interoperability supports "a single source of truth" and needs API interfaces for timely data exchange (p.62).
- **Testing (p.70):** test every module so that each function returns the same result for the same arguments. Document the testing criteria and the test environment as well as the results.
- **Stabilization (p.71):** "2–6 weeks recommended", depending on complexity. The Standard says 4 weeks for large projects and 1–2 for small.
- **Internal Audit (p.21):** for non-high-risk systems, Audit decides its own level of involvement "upon invitation to the project". So invite Audit formally (D-09).
- **Website monitoring (p.59):** a named ICT officer monitors the website daily for availability and reports security vulnerabilities promptly.
- **Electronic signatures and accessibility ("barrier-freedom") (pp.2–3):** both are success factors that must be provided for, the latter under the constitution's equal-opportunity provisions.
- **Review questions** (for example pp.1, 6, 12, 20, 22, 60) are useful as a team training checklist (D-39, D-46).

### 4.9 Companion ICTA documents: GIF, GEA and the Information Security Standard

The Standard does not stand alone. It brings in these three documents, and they refer back to it:
- Std 6.3.1.27(f) requires conformance with the **Information Security Standard**. Std 6.3.1.35 requires an annual audit against it.
- Std 6.3.1.30.4(b) asks for a report on **GEA alignment**.
- Std 7.0 and Annex 8 cover interoperability, which **GIF** now details.
- GEA states that application architecture "must adhere to" **GIF** and the **ICTA Systems and Applications Standard** (GEA p.133).
- The InfoSec Standard aims at a consistent approach "in line with the Government Enterprise Architecture guiding principles" (InfoSec 2.0).
- GIF lists the Information Security Standard 2023 and KS 2952 as **mandatory** organisational standards (GIF p.166).

Citation conventions: **GIF** and **InfoSec** pages are PDF pages; InfoSec is cited by clause. **GEA** pages are printed page numbers.

| Document (file in the project root) | Clauses that matter most when building a system | Feeds tracker documents |
|---|---|---|
| **ICTA GIF:001:2025, Government Interoperability Framework, 3rd ed.** (`Government Interoperability Framework GIF 2025.pdf`) | Technical interoperability principles: API-first, OpenAPI 3.x, TLS 1.3, OAuth2/OIDC, SOA, decentralised security (pp.39–41) · semantic approval is a prerequisite (p.41) · application and infrastructure views: Tier III+ data centres, Kubernetes/OpenShift, **signed images**, IaC, zero-trust networks, IAM, SLA metrics, backup with RPO/RTO, immutable logs (pp.41–50) · **GIP reference architecture**: external and internal API gateways, trusted exchange, no point-to-point (pp.50–55) · service architecture, **DSA validation gate**, semantic conformance gate (pp.55–59) · integration patterns and **decision tree** (pp.59–62) · **API lifecycle and Government API Catalogue** (pp.62–67) · implementation steps: OpenAPI 3.1, AsyncAPI 3.0, conformance and certification before go-live (pp.67–69) · **DPIA for every new system handling personal data** (p.108) · security view and ABBs (pp.108–111) · **five-level data classification** with handling controls (pp.111–113) · security integration steps (pp.113–115) · **security patterns**: API, message, event, key management, zero-trust, policy-as-code, data classification, **Secure DevSecOps pipeline** (pp.115–119) · standards catalogue: TLS, JSON/XML, REST, OAuth/OIDC, SOA, data dictionary, code lists, InfoSec 2023, Records Management 2023, **KS 2952** (pp.163–166) | D-04, D-05 (architecture, interfaces), D-10 (security, DPIA, classification), D-20 (semantic assets, classification), D-27/D-28 (interface and conformance tests), D-36 (gates passed), D-51 (catalogue and register) |
| **ICTA GEA:001:2025, Government Enterprise Architecture, 3rd ed.** (`Government Enterprise Architecture GEA 2025.pdf`) | **GEA principles**, mandatory for investment approval, procurement and assurance: citizen-centricity, whole of government, ecosystem by design, interoperability by design, security and privacy by design, **reuse and modularity**, open standards, lifecycle governance (pp.38–39) · **application architecture principles**: reuse before buy, buy before build; **shared platforms first**; API-led interoperability; technology independence; **mobile-first**; security by design (DevSecOps); user-centric design (pp.127–128) · Application Reference Model and categorisation (pp.128–132) · **Application Portfolio Catalog**; application architecture must adhere to GIF and this Standard (p.133) · AI alignment (pp.133–139) · technology principles: cloud smart, secure by design, shared infrastructure first, open standards, IaC, **data sovereignty and residency in Kenya**, resilience, reuse before build (pp.142–143) · **Architecture compliance process**: architecture brief → ARB triage → compliance review → decision (Approved / Approved with Conditions / Rejected) → reviews at milestones → **dispensation** for exceptions (pp.211–212) | D-01, D-02 (reuse and buy-vs-build), D-04 (architecture), D-18 (dispensations and deviations), D-51 (portfolio), D-54 (post-implementation review) |
| **ICTA-3.003:2023, Information Security Standard** (`Information Security Standard 2023.pdf`) | 5.4 security in project management · **7.1** secure systems acquisition and development (7.1.1–7.1.12) · **7.2** separation of environments and change management · **7.3** cloud security, including the **private cloud model with no multi-tenancy (7.3.9)**, right to audit, privacy, sovereignty and exit-strategy policies · 9.2 information classification (four confidentiality levels) · 9.3 backup, BCP/DR, availability (9.3.3) · **9.4** threat and vulnerability management · **10.4** APIs and interoperability (10.4.1–10.4.10) · **11.2** access control to program source code · 11.3–11.8 identity, privileged access, authentication information, access reviews · 11.9 child online protection · **11.10 data masking** · **11.13** change management · **11.14** incident management, event logging, log protection, administrator logs, clock sync · **12** cryptography and key management · **13.1.3** ICT supply-chain security · 14.4 privacy and protection of PII | D-08 (changes), D-10 (security and privacy verification), D-12/D-16 (secure coding, walkthroughs), D-26 (security and penetration tests), D-42/D-43 (operations, DR, logging), D-49 (supplier and cloud terms), D-57 (annual audit) |

**Where these documents go beyond the Standard or set the bar higher:**
- **Data classification.** GIF's five levels (Public, Internal, Confidential, Restricted, Secret/National Security) carry specific technical controls (GIF pp.112–113). InfoSec 9.2.5 defines four confidentiality levels by impact. Record the mapping between them in D-20.
- **Hosting.** InfoSec 7.3.9 (private cloud, no multi-tenancy) and GEA's Kenya data-residency principle (GEA p.142) restrict public SaaS, CDNs and overseas processors. An exception needs a risk assessment (InfoSec 7.3.2) and a GEA dispensation (GEA p.212).
- **Integration governance.** GIF adds legal (DSA), semantic and pattern approval before any API or integration is deployed (GIF pp.57–59). Plan these approvals as Phase 0/1 dependencies.
- **Supply chain.** InfoSec 13.1.3 (supply-chain security requirements passed down to subcontractors and components) and GIF's Secure DevSecOps pattern (SAST/DAST, dependency and container scanning, policy-as-code gates; GIF p.119) justify an SBOM, dependency scanning and signed artefacts in CI.

### 4.10 Kenyan standards and laws that bind the build (`Kenya-Standards/`, 33 PDFs)

The Standard, GIF, GEA and InfoSec are not the only rules a government system must meet. Ten more ICTA standards, a Kenya Standard (KEBS), three Acts and their regulations, and the regulators' guidance all impose duties. Each duty below takes effect **once the blueprint (D-05) is approved**: in the code, in the tests, in the release and in operations. IT Governance Standard 12.1 lists the laws every MCDA must comply with: CMCA 2018, ATI 2016, KICA, DPA 2019 and others (ITG p.20).

This section was compiled on 2026-12-03 from the copies in `Kenya-Standards/` (folders `ICTA/`, `CA/`, `ODPC/`, `NC4/`, `Laws/`). Before relying on any item, check that the source is still the current edition (see §10).

**Citation conventions for this section.**
- Page numbers are **PDF pages** of the file named in the key table, including the three scanned ODPC documents.
- Acts are cited by section (s.), regulations by regulation (r.), and standards and guidance notes by clause.
- Format: `[KEY clause, p.x]`, for example `[DPA s.43, p.29]`.

**Bindingness.**
- Acts and regulations are **law**.
- ICTA standards bind MCDAs and their contractors.
- KS 2952 is mandatory for public digital services (GIF p.166).
- ODPC guidance notes and the Data Sharing Code state how the regulator **interprets** the law, so treat them as the expected minimum.
- The ERP Standard binds ERP systems only. Its Annex 3 is the only ICTA-published API design rulebook, so this playbook also adopts it as good practice for other government APIs.

#### 4.10.1 Citation keys and files

| Key | Document | File (under `Kenya-Standards/`) |
|---|---|---|
| CLOUD | ICTA-8.003:2023 Cloud Computing Standard, 3rd ed. | `ICTA/Cloud Computing Standard 2023.pdf` |
| DC | ICTA.2.2.002:2023 Data Centre Standard | `ICTA/Data Centre Standard 2023.pdf` |
| NET | ICTA.2.1.003:2023 ICT Networks Standard | `ICTA/ICT Networks Standard 2023.pdf` |
| ERM | ICTA-4.1.003:2023 Electronic Records Management Standard | `ICTA/Electronic Records and Data Management Standard 2023.pdf` (the file name differs from the title) |
| ERMS | ICTA.4.2.003:2023 Electronic Records Management Systems Standard | `ICTA/Electronic Records Management Systems Standard 2023.pdf` |
| DIG | ICTA-4.3.003:2023 Digitization of Public Records Standard | `ICTA/Digitization of Public Records Standard 2023.pdf` |
| ERP | ICTA.6.1.001:2026 Enterprise Resource Planning Systems Standard, 1st ed. (approved 22 Apr 2026) | `ICTA/Enterprise Resource Planning Systems Standard.pdf` |
| ITG | ICTA.5.003:2023 IT Governance Standard, 3rd ed. | `ICTA/IT Governance Standard 2023.pdf` |
| HC | ICTA.7.003:2023 ICT Human Capital and Workforce Development Standard | `ICTA/ICT Human Capital and Workforce Development Standard 2023.pdf` |
| KS2952 | KS 2952-1:2022 Accessibility, ICT products and services, Part 1 Requirements (pp.1–102) and KS 2952-2:2022 Part 2 Conformance (pp.103–216); based on EN 301 549 V3.2.1 | `ICTA/KS 2952 Kenya Standard on Accessibility of ICT Products and Services.pdf` |
| KICA | Kenya Information and Communications Act, Cap 411A (Rev. 2020), Part VIA electronic transactions | `CA/Kenya Information and Communications Act Cap 411A.pdf` |
| KICA-CP | Kenya Information and Communications (Consumer Protection) Regulations 2010 | `CA/KICA (Consumer Protection) Regulations 2010.pdf` |
| COP | CA Industry Guidelines for Child Online Protection and Safety (2025 publication; text titled "2022") | `CA/CA Industry Guidelines for Child Online Protection and Safety 2025.pdf` |
| CMCA | Computer Misuse and Cybercrimes Act No. 5 of 2018 (Gazette text) | `NC4/Computer Misuse and Cybercrimes Act No 5 of 2018 (Gazette).pdf` |
| ATI | Access to Information Act No. 31 of 2016 (Cap 7M) | `Laws/Access to Information Act No 31 of 2016.pdf` |
| ATI-R | Access to Information (General) Regulations 2023, LN 161/2023 | `Laws/Access to Information (General) Regulations 2023.pdf` |
| DPA | Data Protection Act No. 24 of 2019 | `ODPC/Data Protection Act No 24 of 2019.pdf` |
| DPGR | Data Protection (General) Regulations 2021, LN 263/2021 | `ODPC/Data Protection (General) Regulations 2021.pdf` |
| DPRR | Data Protection (Registration of Data Controllers and Data Processors) Regulations 2021, LN 265/2021 | `ODPC/Data Protection (Registration of Data Controllers and Processors) Regulations 2021.pdf` |
| DPCR | Data Protection (Complaints Handling Procedure and Enforcement) Regulations 2021, LN 264/2021 | `ODPC/Data Protection (Complaints Handling and Enforcement Procedures) Regulations 2021.pdf` |
| DSC | ODPC Data Sharing Code 2025 (scanned) | `ODPC/ODPC Data Sharing Code 2025.pdf` |
| GN-AI | ODPC Guidance Note on Artificial Intelligence (Nov 2026) | `ODPC/ODPC Guidance Note - Artificial Intelligence 2026.pdf` |
| GN-BIO | ODPC Guidance Notes on Biometric Data (2025) | `ODPC/ODPC Guidance Note - Biometric Data.pdf` |
| GN-CON | ODPC Guidance Note on Consent (2025, scanned) | `ODPC/ODPC Guidance Note - Consent 2025.pdf` |
| GN-XB | ODPC Guidance Notes for Cross-border Data Transfers (2026) | `ODPC/ODPC Guidance Note - Cross-border Data Transfers 2026.pdf` |
| GN-DPIA | ODPC Guidance Note on Data Protection Impact Assessment (scanned) | `ODPC/ODPC Guidance Note - Data Protection Impact Assessment.pdf` |
| GN-DPO | ODPC Guidance Notes for Data Protection Officers (2026) | `ODPC/ODPC Guidance Note - Data Protection Officers 2026.pdf` |
| GN-POL | ODPC Guidance Notes for Data Protection Policies (2026) | `ODPC/ODPC Guidance Note - Data Protection Policies 2026.pdf` |
| GN-ET | ODPC Guidance Note on Emerging Technologies (Nov 2026) | `ODPC/ODPC Guidance Note - Emerging Technologies 2026.pdf` |
| GN-PET | ODPC Guidance Notes on Privacy-Enhancing Technologies (Nov 2026) | `ODPC/ODPC Guidance Note - Privacy Enhancing Technologies 2026.pdf` |
| GN-CHD | ODPC Guidance Notes for Processing Children's Data (2025) | `ODPC/ODPC Guidance Note - Processing Childrens Data.pdf` |
| GN-PS | ODPC Guidance Notes for Public Sector (2025) | `ODPC/ODPC Guidance Note - Public Sector.pdf` |
| GN-REG | ODPC Guidance Notes on Registration of Data Controllers and Data Processors | `ODPC/ODPC Guidance Note - Registration of Data Controllers and Processors.pdf` |

#### 4.10.2 Which documents apply to this project

Mark each trigger yes or no in D-10 at Gate 0. Every "yes" brings its rows in 4.10.3 into scope.

| Trigger | Documents brought in |
|---|---|
| Always (any MCDA system) | ITG, HC, CLOUD (mobile apps count as cloud services [CLOUD 6.9, p.12]), DC, NET, KS2952, CMCA, ATI/ATI-R (public entities), ERM/ERMS (the system creates records) |
| Processes personal data (almost every system) | DPA, DPGR, DPRR, DPCR, GN-CON, GN-DPIA, GN-POL, GN-DPO, GN-PS, GN-PET, GN-REG |
| Shares or receives personal data with another entity or integration | DSC, GN-XB (if any party, processor or cloud region is outside Kenya) |
| Users may be under 18, or the service targets children | DPA s.33, GN-CHD, COP, KICA-CP r.9 |
| Uses AI, ML, generative AI, agents or recommender features | GN-AI, GN-ET |
| Captures fingerprints, face, iris, voice or other biometrics | GN-BIO, GN-ET, DPGR r.49 (DPIA mandatory) |
| Strategic-interest data: civil registration/ID, elections, public finance, protected systems, basic education, health | DPA s.50, DPGR r.26 (processing or a serving copy in Kenya) |
| E-signatures, e-filing, e-permits, e-payments, legally binding e-records | KICA ss.83G–83S |
| Operator is a CA licensee (telco, SMS/USSD aggregator, application or content service provider) or sends marketing SMS/e-mail | KICA-CP, COP |
| ERP system (finance, HR, procurement, etc.) | ERP in full (Annexes 3 and 4 apply to all government APIs anyway) |
| Digitises or migrates paper or legacy records | DIG, ERM 7.6, ERP 6.6.1 |

#### 4.10.3 What the build must do, by concern

Each row is one obligation, the source and its page, and the tracker documents that hold the evidence. **Bold** marks items that most often surprise delivery teams.

**A. Privacy features the product must provide (DPA, DPGR, GN-CON)**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| Principles | Lawful, fair and transparent processing; purpose limitation; minimisation; accuracy; storage limitation; no transfer out of Kenya without safeguards or consent. Give a reason whenever family or private-affairs data is asked for | [DPA s.25, p.18] | D-03, D-05, D-20 |
| Privacy notice before collection | Show a notice **before** collecting: purpose, recipients, transfers, rights, retention, safeguards. Write it in plain language, make it accessible, and also make it **machine-readable** | [DPA s.29, p.20]; [DPGR r.30, p.18]; [GN-ET p.21] | D-19, D-40 |
| Consent | Separate from the T&Cs and prominent. **Granular** per processing type. Give the identity of the controller and of third parties. Withdrawing must be as easy as giving, and withdrawal stops processing. **Store a consent record** (who, when, which text version, what was shown) as proof. Get fresh consent if the purpose changes. Never switch the lawful basis retrospectively | [DPA s.32, p.22]; [DPGR r.4, p.4; r.29, p.18]; [GN-CON pp.6–10] | D-20 (consent store), D-10 |
| Data-subject rights endpoints | Self-service or workflow, with SLA timers: **access in 7 days** [DPGR r.9, p.8]; rectification in 14 days, and notice of a refusal in 7 [r.10, pp.8–9]; **portability in 30 days in a structured, commonly used, machine-readable format** [DPA s.38, p.26; DPGR r.11, p.9]; **erasure in 14 days** [DPGR r.12, pp.9–10]; restriction in 14 days [r.7, p.6]; objection [DPA s.36, p.25]; requests to deal anonymously or pseudonymously [DPGR r.20, p.14]. Parents or guardians exercise a minor's rights [DPA s.27, p.19] | as cited | D-03 (requirements), D-24 (tests), D-42 (procedure) |
| Indirect collection | When the data did not come from the data subject, inform them within 14 days | [DPGR r.6, p.6] | D-19 |
| Automated decisions | No decision **based solely** on automated processing that has legal or similarly significant effects, unless an exception applies. Tell the user, explain the logic, offer human review, and prevent errors | [DPA s.35, p.24]; [DPGR r.22, p.15] | D-05, D-10 |
| Direct marketing | Opt-out must be visible, need minimal effort, be free and be **accessible to persons with disabilities**. Stop within 7 days. Automated direct marketing in Kenya must be **opt-in** | [DPA s.37, p.25]; [DPGR r.16, p.12; r.18, p.13]; [KICA-CP r.17, pp.8–9] | D-03, D-24 |
| Retention and disposal | A retention schedule per data class, with periodic review. Erase, anonymise or pseudonymise automatically at expiry | [DPA s.39, p.26]; [DPGR r.19, p.13]; [GN-POL p.21] | D-20, D-42 |
| Privacy by design and by default | Technical and organisational measures at design time and at run time. Collect only what is needed **by default**. Pseudonymisation and encryption. Ability to restore. Test that the measures work | [DPA s.41, p.27]; [DPGR rr.27–36, pp.18–20] | D-05, D-10 |

**B. Children and age assurance**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| Parental consent and age verification | Age gate or verification proportionate to the risk: date of birth, ID, an age gate or a third-party check. Collect only the data needed to do it. Verify that the person consenting is the parent or guardian, for example by signed form, e-mail, ID or e-signature. Withdrawal must be possible by the same channel | [DPA s.33, p.23]; [GN-CHD 9.2–9.5, p.20] | D-03, D-10, D-24 |
| Child-safe defaults | Highest privacy by default for child accounts (private profile, minimal sharing). Auto-delete at the end of retention. Controls on algorithms and advertising | [GN-CHD 14, p.30]; [COP 8.2.9, p.8] | D-05 |
| Safety features | Reporting and takedown routes for harmful content. A complaints process that **captures and submits evidence**. T&Cs that prohibit CSAM. Parental blocking where the operator is a licensee | [COP 8.2.5–8.2.8, p.8; 8.2.12, p.9]; [KICA-CP r.9, p.5] | D-03, D-40 |
| DPIA | Processing children's data triggers a mandatory DPIA | [DPGR r.49(1)(e), p.26] | D-10 |

**C. Security engineering**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| Encryption baseline | The ODPC "requires" encryption of personal data, especially sensitive data, **at rest and in transit**. Use E2EE where the risk warrants it | [GN-PET p.22]; [GN-XB p.26]; [DPA s.41(4)(c), p.27] | D-05, D-10 |
| Key management | Keys from a CSPRNG, stored in an HSM or equivalent, access-controlled, rotated, revocable, with documented recovery. **Encryption keys for cloud-hosted MCDA data are owned and managed by GoK** | [GN-PET p.23]; [CLOUD 6.8, p.12] | D-05, D-42 |
| Pseudonymisation | Pseudonymised data is still personal data. Hold the re-identification key separately | [GN-PET p.21] | D-20 |
| Access and MFA | Need-to-know access. MFA on as many accounts as possible. Correct cloud configuration | [DPGR r.32(d), p.19]; [GN-XB p.26] | D-45 |
| Vulnerability testing | **Regularly review and test software for vulnerabilities** (a regulation, not just good practice) | [DPGR r.32(k), p.19] | D-26, D-57 |
| Authorised testing only | Pentest and DAST tooling is lawful only for **authorised** testing or protection. Get written authorisation from the system owner before every test, and keep it on file | [CMCA s.18(3)(a), p.20] | D-26 |
| Joiners and leavers | Revoke all access codes **immediately** on termination of employment. Automate deprovisioning | [CMCA s.41, p.30] | D-45, D-42 |
| Separation of duties | Enforce segregation of duties and maker-checker **in the system** for financial and approval workflows | [ERP 6.3.3, p.21]; [ITG 14.3(c), p.22] | D-05, D-24 |
| Network | Encrypt sensitive information on the network. Segment it. Change default IDs. Manage configurations and patch | [NET 8.9, pp.22–23] | D-42 |

**D. Logging, audit trails and evidence**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| Audit trail as a routine control | Backups and logs for security. **Audit trails and event monitoring.** Breach detection and handling routines | [DPGR r.32(g)–(j), p.19] | D-05, D-42 |
| Unalterable audit metadata | Record the action, user and date-time for every record event. **No one, including administrators, can alter it.** Log administrator parameter changes and unauthorised attempts. External auditors must be able to inspect the trail | [ERMS 7.14.1–7.14.6, p.20; 7.13.16, p.19] | D-05, D-57 |
| API log fields | Request ID (correlation), ISO 8601 timestamp, client IP or key, user ID, endpoint and method, request and response sizes, processing time, status. **Security events:** authentication attempts, authorisation failures, validation failures, rate-limit hits. Also log authorisation decisions | [ERP Annex 3 §3.4.1, p.41; §3.2.2, p.39] | D-05, D-42 |
| Severity handling | Use RFC 5424 syslog severities. Severities 0–2 need immediate action; 3–4 are conditional | [NET 8.8(iii)–(v), p.22] | D-42 |
| Cloud audit trails | Retain and regularly review the CSP's login and personal-data-change histories | [GN-XB p.26]; [CLOUD 8.1, p.18] | D-42 |
| Preservable evidence | Logs and traffic data must be exportable with integrity for preservation and production orders, which can run for 30 days and be extended | [CMCA ss.50–51, pp.35–37] | D-42 |
| Agentic AI actions | Keep a complete, **tamper-evident** log of the actions taken, tools invoked, data accessed and approvals given | [GN-AI p.54] | D-05 |

**E. Incidents and breaches: build the detection and the notification data**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| Cyber-attack report to NC4 | An operator of a computer system must report attacks, intrusions and disruptions to the National Computer and Cybercrimes Co-ordination Committee **within 24 hours**. Include how it happened, the number affected, the risk of harm and any reasons for delay | [CMCA s.40, p.30] | D-42 (incident runbook) |
| Personal-data breach to ODPC | Notify the Data Commissioner **within 72 hours**. A processor notifies the controller within 48 hours. Tell data subjects in writing | [DPA s.43, p.29] | D-42 |
| Notifiable categories | A breach is notifiable if it exposes an **ID number plus a Second Schedule data item**, or **account credentials** (passwords, security answers, biometrics). Tag these fields in D-20 so the incident tool can work out notifiability | [DPGR r.37, p.21] | D-20 |
| Notice content | Record the date and circumstances of discovery and a chronology of the steps taken. Build the incident record with these fields | [DPGR r.38, p.21] | D-42 |
| Liability | Fines of up to KES 5m or 1% of turnover [DPA s.63, p.39]. A body corporate can be fined up to KES 50m, and **principal officers are personally liable** unless they show due diligence [CMCA s.43, p.31] | as cited | D-10 (risk) |

**F. Records, e-transactions and access to information**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| Capture records from business transactions | Integrate the business application with an ERMS or records store. Capture metadata automatically at capture time. Assign unique, non-editable IDs and automatic date-times | [ERMS 7.1.1, p.12; 7.2.6–7.2.11, pp.12–13; 7.8, p.15]; [ERM 7.3.4, p.13] | D-05, D-20 |
| No alteration or deletion | Records stay complete and unaltered. Nobody, including administrators, deletes a record outside an approved disposal authority. Support legal holds | [ERMS 7.1.3–7.1.4, p.12; 7.12.1, p.18; 7.17, pp.22–23]; [ERM 7.2.7, p.13] | D-05 |
| Legally valid e-records | Make records accessible for later reference. Keep the original format, or a demonstrably accurate one. **Retain the origin, destination and date-time of dispatch and receipt.** Assure integrity from creation | [KICA ss.83G–83I, pp.58–59]; [ATI-R r.23(2), p.13] | D-05, D-20 |
| E-signatures | Where a law requires a signature, use an **advanced electronic signature**: created on a signature-creation device, uniquely linked to and controlled by the signatory, with any change to the signature or the data detectable. The certification-service provider must be CA-licensed. Attribution and acknowledgement-of-receipt rules apply | [KICA s.83O, p.60; ss.83D–83E, p.57; ss.83L–83M, pp.59–60] | D-05, D-49 |
| Government e-forms and payments | Filings, licences, permits and payments may be made electronically in the forms the Minister prescribes | [KICA s.83S, pp.61–62] | D-03 |
| Retention and disposal | Retention schedules approved by KNADS. Preservation formats: PDF, PDF/A, relational database, ASCII, SGML. Secure obliteration on disposal | [ERM 7.7.1–7.7.3, p.15]; [ERMS 7.18.10, p.25] | D-20, D-42 |
| Search and redaction | Search must never reveal records the user is not authorised to see. Provide redacted extracts | [ERMS 7.20.13, p.27; 7.23, p.28] | D-24 |
| Computerised, disclosable records | Public entities computerise their records systems. Altering, blocking, erasing or concealing a record to defeat an access request is an **offence** | [ATI s.17(3)(c), pp.14–15; s.18, p.15] | D-05 |
| Disclosure formats | Proactive and reactive disclosures in **machine-readable** formats, in the official languages, and **accessible (current WCAG)** | [ATI-R r.9, p.6; r.12, p.8] | D-03 |
| ATI request register | If the system handles information requests, the register needs: reference number, requester, dates, life-or-liberty flag, actions, **full or redacted disclosure**, reasons for refusal, withdrawal and review outcome. Decide within 21 days; give access within 2 working days of payment | [ATI-R r.22, pp.12–13]; [ATI s.9, p.11; s.11, p.12] | D-03 |

**G. Hosting, residency and cloud**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| No critical apps in public cloud | Critical applications are not hosted in public cloud. MCDA data is stored and processed in Kenya. Use only ICTA-accredited cloud providers in Tier III+ facilities | [CLOUD 6.2, 6.5, 6.11, 6.13, p.12] | D-04, D-49 |
| Mobile apps are cloud services | A mobile app that stores, processes or transports MCDA information outside the network boundary is a cloud service and must meet CLOUD | [CLOUD 6.9, p.12] | D-04 |
| Strategic-interest data in Kenya | Process on a server and in a data centre in Kenya, **or** keep at least one serving copy there. This covers civil registration/ID, elections, public finance, protected systems, basic education and health | [DPA s.50, p.34]; [DPGR r.26, p.17]; [GN-PS p.26] | D-04 |
| Biometrics | Keep at least **one full, up-to-date serving copy of biometric data in a Kenyan data centre** | [GN-BIO 10.6, p.33] | D-04 |
| Cross-border transfers | Transfer only with safeguards, adequacy, necessity or consent. Document the transfer and demonstrate the safeguards before, during and after it | [DPA ss.48–49, p.32]; [GN-XB pp.15–25] | D-49 |
| Versioned services | Label each service change with a version. Run the older version in parallel for the agreed period | [CLOUD 8.5.3–8.5.4, p.19] | D-37 |
| Portability and exit | Avoid lock-in, provide reversibility and an exit in open, machine-readable formats with a data dictionary. Certify deletion, including from backups | [CLOUD 8.7, 8.10, pp.19–20]; [ERP 6.1.2.5, pp.15–16; 6.6.1, p.24] | D-49 |
| Availability | Data centre and WAN SLA of at least 99.99% (the course says 99.999%; see 4.10.4). Provide failover. Keep a DR plan for every service | [DC 15.0.3, p.17; 7.1.16, p.12]; [NET 8.7(v), p.22]; [ITG 11.4.1(c), p.19] | D-42, D-49 |

**H. APIs and data exchange (ERP Annex 3 and 4, DSC)**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| Resource design | Use plural nouns in lowercase-hyphenated paths (`/service-requests`), standard HTTP verbs and the listed status codes | [ERP Annex 3 §3.1.1, p.37] | D-05 |
| Versioning and deprecation | Version in the path (`/api/v1/…`) or with `Accept: application/vnd.govke.v1+json`. No breaking changes in minor versions. **Give 6 months' deprecation notice and support deprecated versions for 12 months**, with migration guides | [ERP Annex 3 §3.1.2, p.37] | D-05, D-38 |
| Message envelope | Request and response `metadata` carries `requestId`, `timestamp` and `sourceSystem` or `status` | [ERP Annex 3 §3.1.3, p.38] | D-05 |
| AuthN and AuthZ | OAuth 2.0: authorization code for web, client credentials for server-to-server. **1-hour JWT expiry** with refresh tokens. API keys held in a KMS and **rotated quarterly**. RBAC scopes and **ownership checks** on every resource | [ERP Annex 3 §3.2.1–3.2.2, pp.38–39] | D-05, D-26 |
| Validation and rate limits | JSON Schema validation, size limits and content-type checks. Rate limits of 1,000/min per key and 100/min per user, with a 20% burst, and `X-RateLimit-*` headers | [ERP Annex 3 §3.2.3–3.2.4, p.39] | D-05, D-26 |
| Documentation | An OpenAPI spec covering auth, endpoints, examples, error codes and rate limits. Publish it in Swagger UI, as a PDF manual, on a developer portal and in changelogs | [ERP Annex 3 §3.3, pp.40–41] | D-41 |
| Errors | `error{code,message,details[],requestId,timestamp}` with the codes VALIDATION_ERROR, AUTH_REQUIRED, ACCESS_DENIED, RESOURCE_NOT_FOUND, RATE_LIMITED, SERVER_ERROR, MAINTENANCE | [ERP Annex 3 §3.5, p.42] | D-05 |
| Reference data | ISO 3166-1 alpha-3 countries, ISO 4217 currencies, ISO 639-1 languages, ISO 8601 dates and times. Master data has an owner, a steward and a custodian, and is validated at entry | [ERP Annex 4 §4.4.2, p.46; §4.1.2, pp.43–44; §4.2.3, p.45] | D-20 |
| Integration contract | Documented interfaces and schemas, standard authentication, metadata on every exchange, certification of each integration and integration monitoring | [ERP 6.6.2, p.25] | D-28 |
| Data Sharing Agreement | Have a DSA before any routine sharing. It sets out: parties, purpose and basis, data categories, transfer method, **security measures**, retention and deletion, update frequency, file format and custodial responsibility. The receiver may **not match** shared data to other records to identify people, and must **return or destroy** it with written confirmation | [DSC 3.2–3.5, pp.7–12]; [DPGR r.21, p.14] | D-28, D-49 |
| Minimum data | Before building a feed, test whether anonymised or aggregate data would do. Share only the minimum | [DSC 3.6, p.12; 4, p.14] | D-20 |

**I. Accessibility (KS 2952 and related duties)**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| Web and mobile web | KS 2952 web conformance is WCAG 2.1 Level AA (clauses 10.2–10.5 plus 10.7). Web apps, including mobile web apps, count as web pages. The playbooks' WCAG 2.2 AA target meets this, but keep the markup valid because KS 10.5.1.1 still cites SC 4.1.1 Parsing | [KS2952 10.1, p.42; 10.5.1, p.47; 10.7, p.48] | D-24, D-26 |
| Native and mobile apps | Clause 12 (software) explicitly covers **mobile applications**: perceivable, operable, understandable, robust, and interoperable with assistive technology | [KS2952 12.1.1(e), p.60; 12.2–12.6, pp.61–74] | D-24 |
| Generated documents | PDFs, reports and downloads the system produces must meet clause 11 (non-web documents) | [KS2952 11, pp.48–60] | D-24 |
| Documentation and support | An accessibility statement and help explaining the accessibility features. The documentation itself must be accessible. Support channels must be accessible and give accessibility information | [KS2952 13.1–13.2, pp.79–80] | D-40, D-42 |
| Test methods | Use the Part 2 conformance test procedures as the D-24/D-26 accessibility test basis | [KS2952 Part 2, web from p.147, software around pp.193–198] | D-24 |
| Accessible rights channels | Consent, privacy notices, rights channels and opt-outs must be accessible. Where biometrics are used, offer a **non-biometric alternative** at no extra cost or delay. Complaints must be accessible to persons with disabilities | [GN-ET p.21]; [DPGR r.16(1)(e), p.12]; [KICA-CP r.8, p.5] | D-03 |

**J. AI, biometrics and other emerging technology**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| AI lifecycle controls | Training: storage limitation, **bias testing** and documentation of the model (data, architecture, parameters, test results) (p.40). Pre-deployment: an explainability review, DPO sign-off, and synthetic or anonymised test data where possible (p.41). Operation: monitoring for drift and discrimination, DPIA reviews and an **AI incident register** (pp.42–43). Decommissioning: data disposal (p.43) | [GN-AI Stages 3–7, pp.40–43] | D-10, D-24, D-42 |
| Generative AI | Record a lawful basis for training and prompt data. **Test for personal-data leakage before launch and after each retraining.** Tell users they are dealing with AI. Provide a route to correct or delete personal data that appears in outputs | [GN-AI p.53] | D-10, D-24 |
| Agentic AI | Document and enforce the action scope. Require **human approval before high-impact or irreversible actions.** Provide pause, interrupt and rollback. Keep a tamper-evident log. Assess **prompt injection** risk. Name an accountable person | [GN-AI p.54] | D-05, D-10 |
| AI governance | An AI system inventory, including AI embedded in products. Controls on staff use of third-party AI services ("shadow AI"). Retention of assurance evidence | [GN-AI p.52]; checklists [GN-AI Annex 1, p.57; Annex 2, p.59] | D-51 |
| Vendor AI training | ERP vendors may not use government data for any secondary purpose, **including AI/ML training** | [ERP 6.1.2.5, p.15] | D-49 |
| Biometrics | DPIA mandatory. Privacy by design with encryption, access controls and audits. Localise to Kenya. Test across skin tone, gender, age and disability | [DPGR r.49(1)(c), p.26]; [GN-BIO 10.3, p.30; 10.6–10.7, p.33]; [GN-ET p.21] | D-10 |
| Blockchain and IoT | Reconcile ledger immutability with the right to erasure, and address IoT data-protection risks | [GN-ET pp.23, 26–27] | D-04 |

**K. Code, delivery and acceptance practices**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| English in code | **All source code, identifiers, comments, database field names and system messages in English.** Localise the UI only | [ERP 6.1.2.6(f), p.17] | D-12, D-16 |
| Engineering baseline | Current, vendor-supported tools. Version control for code, config and documents. Deployment automation. Automated unit, integration and performance tests. MCDA staff have access to dev and test environments. No black boxes | [ERP 6.1.2.6, pp.16–17] | D-15, D-41 |
| Source ownership and escrow | Source code and IP assigned to GoK by **present-tense assignment** (or perpetual rights). Escrow of buildable source, dependencies and build scripts, **updated every major release and at least twice a year**. Keep an OSS inventory with licences | [ERP 6.1.2.4, pp.14–15] | D-49 |
| Configuration over customisation | Any customisation needs a Customisation Impact Statement approved by the ICT Steering Committee. Run change and configuration management with a CMDB | [ERP 6.1.2.1, p.12; 6.1.3, p.18] | D-08, D-18 |
| Competence and conduct | Developers follow organisational SDLC and naming standards, document their own work, test against the design and comply with legislation. ICT professionals are **ICTA-registered**, and suppliers are ICTA-accredited (categories ICTA-2 to ICTA-8 are for local contractors only) | [HC Annex A.4, pp.35–37; 9.1.4.2.2(vi) application security, p.22]; [ITG 14.3(f), p.22; 11.4.4, p.19; App 22, p.63] | D-06, D-39, D-49 |
| Methodology | The chosen methodology (waterfall, agile, Scrum) is documented and follows the Systems & Applications Standard | [ITG 9.5(h), p.16] | D-06 |
| System access after training | Grant user access only after role training | [ERP 6.2.1.1(b), p.18] | D-45, D-46 |
| Acceptance and support | **Final System Acceptance Certificate**: UAT signed off and all Critical and High defects closed. Then **6 months of post-implementation support** (ERP systems) | [ERP 6.4.7, p.23] | D-35, D-50, D-53 |
| Closing | Formal handover and sign-off, knowledge transfer, support documents, lessons learned, end-project report. Regular system audits with ICTA | [ITG 10.5, p.18; 11.6.1(c), p.20] | D-43, D-54, D-55 |

**L. Data migration and digitisation**

| Obligation | What to build or do | Source | Evidence |
|---|---|---|---|
| Conversion testing | Test files, data cleansing, proof of no loss, and the source kept until the destination is verified. KNADS authorises disposal of the source | [DIG 7.5, p.13]; [ERM 7.6, p.14] | D-29, D-44 |
| Independent verification | A validation team separate from the conversion team, with a baseline, acceptance criteria and an issue log | [DIG 7.7–7.8, pp.13–14] | D-44 |
| Digitised images | Masters at 300 PPI for documents and 600 for photos, lossless; TIFF masters and JPEG access copies per Annex A; open formats. Metadata: unique ID, date-time, agent, hardware and software | [DIG 7.2.1, p.11; 7.3.5, p.12; 7.6.2, p.13; Annex A, p.15] | D-20, D-44 |

**M. Registrations, assessments and notices due before go-live**

| Obligation | What to do | Source | Evidence |
|---|---|---|---|
| ODPC registration | The MCDA, and every processor including the vendor, are registered. Sectors such as education, health, financial services, telecoms, transport and ride-hailing must register **regardless of size**. Report changes within 14 days | [DPA s.18, p.15]; [DPRR r.4; r.13, p.5; Third Schedule, p.13]; [GN-REG p.20] | D-49, D-48 |
| DPIA | Mandatory triggers include automated decisions, biometrics, children, large scale, dataset matching and innovative technology. **Submit the DPIA to the ODPC 60 days before processing starts** | [DPA s.31, p.21]; [DPGR rr.49–50, p.26]; [GN-DPIA 9.A–9.B, pp.8–10] | D-10 (start it at Gate 0) |
| DPO and policy | Publish the DPO's contacts on the website and in the rights channels. Keep a data protection policy and a RoPA (data map) | [GN-DPO p.20]; [DPGR r.23, p.15]; [GN-POL p.20] | D-19, D-20 |
| Processor contracts | Written controller-processor contracts. No sub-processor without the controller's authorisation | [DPA s.42, p.28]; [DPGR rr.24–25, p.16]; [DSC 3.8, p.13] | D-49 |
| Child online protection | Where COP applies: a published COP policy, a focal point, a complaints procedure submitted to the CA, and safeguards written into third-party agreements | [COP 8.1.1, pp.7–8; 10.2, p.9; 14.2, p.10] | D-49, D-38 |
| Evidence on demand | ODPC complaints require a response **within 21 days**, so consent records, logs and the request history must be retrievable quickly | [DPCR r.11, p.6] | D-42 |

#### 4.10.4 Where these documents change the build defaults in Playbooks 1–4

1. **Error format.** ERP Annex 3 prescribes its own error envelope and codes, while Playbook 3 uses RFC 9457. For an ERP, or where the national gateway expects ERP Annex 3, use the ERP envelope, or return RFC 9457 with the ERP `code`, `requestId` and `timestamp` as extension members. Record the choice in D-18.
2. **Token lifetime.** ERP Annex 3 sets JWT expiry at 1 hour. Shorter access tokens, for example 15 minutes, are allowed because they are stricter, but the refresh-token design must still meet the 1-hour ceiling.
3. **OpenAPI version.** The ERP example uses OpenAPI 3.0.3, while GIF asks for 3.1 (GIF p.68). Write 3.1 and, if a consumer needs 3.0.3, generate a 3.0.3 copy.
4. **Deprecation policy.** Adopt ERP's 6 months' notice and 12 months' support as the government default, unless a GIF catalogue SLA says otherwise.
5. **Data classification.** Four schemes coexist. Keep one master mapping in D-20:

   | Source | Levels |
   |---|---|
   | GIF (pp.112–113) | 5 levels |
   | InfoSec 9.2.5 | 4 levels |
   | ERM 7.5.3 (GoK Protective Security Manual 2018, p.13) | Top Secret, Secret, Confidential, Restricted |
   | ERP Annex 4 (p.44) | Public, Internal, Confidential, Restricted |

   ERMS 7.13.21 defaults records to "Unclassified" (p.19).
6. **Availability.** DC 15.0.3 and NET 8.7(v) set 99.99%; the course says 99.999%. Contract the infrastructure SLA at 99.99% (or better), and set the service SLO in D-56 honestly against it.
7. **Two clocks for one incident.** CMCA s.40 requires 24 hours to NC4 for an attack; DPA s.43 requires 72 hours to the ODPC for a personal-data breach. One incident may trigger both. The runbook (D-42) must start both timers.

#### 4.10.5 Known defects in the source documents

| Defect | Source | What to do |
|---|---|---|
| Cloud Standard 6.15 is printed as "5.15.x" | CLOUD p.13 | Cite the clause as 6.15 |
| The ERP table of contents numbers sections differently from the body (6.5 vs 6.6) | ERP | Cite the body numbering used here |
| The Annex 3 OpenAPI heading is numbered "4.3.1" | ERP p.40 | — |
| The Digitization Standard's document-control page carries the ERM title | DIG | — |
| The COP guidelines' cover says 2025 but the text says "2022" | COP | — |
| ODPC guidance notes carry 2026–2027 running headers and printed page numbers that differ from the PDF pages | GN-AI, GN-ET, GN-PET | Always cite PDF pages |

---

### 4.11 Certifications and registrations for the delivery team

The Standard and the ICTA standards ask for **qualified, certified people and registered organisations**:
- critical applications are "manned by qualified Government ICT staff who have been accredited by ICT Authority" (Std 6.3.1.27(a), p.23);
- ICT professionals are ICTA-registered (the head of ICT included) and suppliers ICTA-accredited [ITG 9.3(c), p.15]; [ITG 14.3(f), p.22]; [ITG 11.4.4, p.19];
- the Human Capital Standard names certification areas for systems development (SDLC, requirements engineering, QA and testing) [HC 9.1.2.1.2, p.19], database administration [HC 9.1.3.2, p.21] and information security, including **application security** [HC 9.1.4.2.2, p.22], and project management, where it lists PMP, PRINCE2, Certified ScrumMaster and PMI-ACP by name [HC 9.1.5.2, p.23]; it also sets up the accreditation of ICT professionals [HC 9.5, p.30];
- the IT Governance Standard names PMBOK/PRINCE2 for project management and agile or Scrum methods [ITG 9.5(g)–(h), p.16].

Apart from the ICTA accreditation and the organisational registrations in Part A, no single certificate is mandated. Part B lists the certifications that best match each duty in this playbook. Use it to staff the roles in D-06 and to set the competence requirements in vendor contracts (D-49). Links and costs were checked on 2026-12-03 from the issuers' own pages (a few list prices are older, as marked); confirm fees, versions and exam windows on the issuer's site before registering. **Every certification in Part B is paid.** Part C separates the few free certifications (none of them accredited) from free certificates of completion and free preparation material.

**Full catalogue per standards folder:** `Certifications/` holds one file per standards folder. Each file has Part 1 (certifications tied to that folder's standards, cited by file and page), Part 2 (certifications for its development stacks), and the retired and excluded items, with prices checked 2026-12-04. Part B below is the short list. Done so far: `Certifications/Backend-Certifications.md` (Playbooks 3 and 4); `Certifications/Kenya-Certifications.md` (all categories: ICTA, ODPC, CA and KRA items, and the certifications the HC Standard names by role); `Certifications/Mobile-Certifications.md` (Playbook 1); `Certifications/Web-Certifications.md` (Playbook 2); `Certifications/FullStack-Certifications.md` (Playbook 4 system team); `Certifications/ERP-Certifications.md` (category 6 ERP: ICTA ERP Standard certification duties, KRA eTIMS integrator certification, SAP, Oracle, Business Central, Odoo and Zoho); `Certifications/Desktop-Certifications.md` (desktop on macOS, Linux and cross-platform frameworks: Apple Developer ID, Microsoft Store, Artifact Signing, Flathub, LFCS/LPIC-1/RHCSA, Apple exams); `Certifications/Data-Analytics-Certifications.md` (category 7 data and analytics: CDMP, CAP, GradStat/CStat, AIGP, AAIA, cloud data and ML exams, dbt, PL-300/DP-600); and `Certifications/Geospatial-Certifications.md` (shared geospatial set: GISP, ASPRS, OGC product conformance, Kenyan Licensed Surveyor, QGIS and Esri). All nine certification files are done. Cross-cutting: `Certifications/Google-Free-Certifications.md` lists every free Google credential (Analytics, Ads, Play Store Listing, Educator certifications; Google Skills, Kaggle and Android badges; scholarships and voucher routes) mapped to the nine areas. Index: `Certifications/Certification-Bodies-Index.md` lists all 102 certification bodies and vendors named in the folder, in 10 groups, with what each issues and which files cite it. **Free credentials by group:** `Certifications/Free-Group-A-Kenyan-Bodies.md` to `Free-Group-J-Learning-Platforms.md` (10 files) list, for each group, the genuinely free certifications, registrations and certificates of completion, with registration links and what is not free. The strongest free items: KRA eTIMS and PIN registration; Oracle Fusion Process Essentials and Foundations (free to all, including the ERP super-user certification); free Microsoft Store, Flathub and Snap Store accounts and the Apple fee waiver for government free apps; GitHub Foundations and Huawei HCIA for students; freeCodeCamp Foundational C#. **By how fast you can certify:** `Certifications/Free-Certified-Now.md` (sign up and take the exam today: Apollo Associate, Google Analytics, Google Ads, Google Play Store Listing, Microsoft Applied Skills, DHS Trusted Tester) and `Certifications/Free-Certified-Later.md` (voucher, programme or booked exam first: Oracle, GitHub Foundations, MongoDB, Huawei HCIA, Google Educator, SAP, Odoo, KRA eTIMS integrator).

**A. Kenyan accreditation and organisational registrations**

| What | Who | Why it matters | Cost | Register |
|---|---|---| --- |---|
| **ICTA accreditation of ICT professionals** (3-year validity, then recertification) | Government ICT staff, especially on critical applications; vendor professionals | Std 6.3.1.27(a), p.23; [ITG 14.3(f), p.22]; [HC 9.5, p.30] | Paid (KES), registration + yearly fee by category [HC Annex A.19, p.174]: Technician 600 + 500; Graduate 1,000 + 1,000; Practitioner 2,000 + 1,000; Professional 5,000 + 3,000 | [ICTA Professional Accreditation portal](https://professionals.icta.go.ke/) ([application process](https://professionals.icta.go.ke/application-process)) |
| **ICTA accreditation of ICT suppliers and contractors** | The vendor building the system | [ITG 11.4.4, p.19]; master §4.10.3 K | Paid (KES): KES 15,000–30,000, by ICTA category | [ICTA Accreditation portal (suppliers)](https://accreditation.icta.go.ke/) |
| **ODPC registration** of data controllers and processors (certificate valid 24 months; renew 30 days before expiry) | The MCDA, the vendor and every processor | [DPA s.18, p.15]; [DPRR r.13, p.5] | Paid (KES): public entity KES 4,000; renewal KES 2,000 every 2 years; a state or county department pays for its agencies [DPRR Second Schedule, pp.11–12]; [DPRR r.6, p.3] | [ODPC registration portal](https://dataportal.odpc.go.ke/Account/Register) |
| **ISO/IEC 27001:2022 certification** of the organisation's ISMS, offered in Kenya by KEBS (KENAS-accredited) | The MCDA, or the hosting provider | The ICTA Information Security Standard and the Data Centre Standard build on ISO/IEC 27001/27002 [DC 12.0.1, p.17] | Paid: KEBS quotes per organisation (audit days) | [KEBS certification schemes](https://kebs.org/certification-schemes/) |

**B. Individual certifications by duty**

| Duty in the playbooks | Certification (issuer) | Who | Why it matters | Cost | Register | Playbooks |
|---|---|---|---| --- |---|---|
| Secure development lifecycle | **CSSLP**, Certified Secure Software Lifecycle Professional (ISC2) | Tech leads, security lead, architects | Covers the secure SDLC the playbooks require: security requirements, threat modelling, secure coding, testing, deployment and supply chain (InfoSec 7.1; [HC 9.1.4.2.2, p.22]) | Paid: US$599 | [ISC2 CSSLP](https://www.isc2.org/certifications/csslp) | 1–5 |
| Security baseline for every developer | **Security+** (CompTIA) | All developers and testers | Entry-level proof that developers can "prevent, find and fix" common vulnerabilities (InfoSec 7.1.9–7.1.11) | Paid: US$425–439 (2026 US retail; SY0-801 launched 17 Nov 2026, SY0-701 open until 11 Jun 2027) | [CompTIA Security+](https://www.comptia.org/en/certifications/security/v8/) ([voucher store](https://store.comptia.org/)) | 1–5 |
| Mobile app security testing | **GMOB**, Mobile Device Security Analyst (GIAC) | Mobile security tester, mobile lead | Assessing iOS and Android apps and devices; supports MASVS/MASTG verification (Playbook 1 §10) | Paid: US$999 attempt (training extra) | [GIAC GMOB](https://www.giac.org/certification/mobile-device-security-analyst-gmob) | 1, 4 |
| Web and API security testing | **BSCP**, Burp Suite Certified Practitioner (PortSwigger) | Web and API testers, security-minded developers | Hands-on exploitation of the web and API flaws the ASVS and API Top 10 controls target (Playbooks 2–3) | Paid: US$99, plus a Burp Suite Professional licence | [PortSwigger BSCP](https://portswigger.net/web-security/certification) | 2, 3, 4 |
| White-box web application review | **OSWE**, OffSec Web Expert (OffSec, WEB-300) | Senior application-security reviewer or pentester | Source-code-led attack review, matching the code-review and pen-test steps | Paid: WEB-300 course + exam bundle, US$1,749 list | [OffSec OSWE / WEB-300](https://www.offsec.com/courses/web-300/) | 2, 3, 4 |
| Software testing | **ISTQB Foundation (CTFL)** plus specialist modules: **Mobile Application Testing (CT-MAT)**, **Security Test Analyst / Engineer (CT-STA / CT-STE)**; CT-SEC is being retired | Test lead, testers | Std 6.3.1.28, p.23 and Annex 9 testing duties; [HC 9.1.2.1.2, p.19] (QA and testing) | Paid: fee set by each exam provider | [ISTQB certifications](https://istqb.org/certifications/) ([exam providers](https://istqb.org/exam-providers/)); mobile: [ISTQB CT-MAT](https://istqb.org/certifications/certified-tester-mobile-application-testing-ct-mat/) ([exam providers](https://istqb.org/exam-providers/)) | 1–5 |
| Container platform security | **CKA**, then **CKS**, Certified Kubernetes Security Specialist (Linux Foundation / CNCF) | Platform and DevOps engineers | GIF expects hardened Kubernetes/OpenShift with signed images and policy-as-code (GIF p.47); CKS requires CKA first | Paid: US$445 each for CKA and CKS (2026 list price; bundle prices change with promotions) | [Linux Foundation certification catalog (CKA, CKS)](https://www.linuxfoundation.org/certification) | 3, 4 |
| Information security management | **ISO/IEC 27001 Lead Implementer** (PECB) | Security lead, ICT security officer | Operating the ISMS that the InfoSec Standard and [DC 12.0.1, p.17] assume | Paid: exam US$1,000 + certification US$500 (bundled with partner training) | [PECB ISO/IEC 27001 Lead Implementer](https://pecb.com/en/education-and-certification-for-individuals/iso-iec-27001/iso-iec-27001-lead-implementer) | 3, 4 |
| Security and system audit | **CISA**, Certified Information Systems Auditor (ISACA) | Internal audit, QA reviewers | The annual security audit (Std 6.3.1.35, p.26; D-57) and the D-09/D-10 reviews | Paid: US$575 member / US$760 non-member, + US$50 application | [ISACA CISA](https://www.isaca.org/credentialing/cisa/get-cisa-certified) | 3, 4 |
| Privacy engineering | **CIPT**, Certified Information Privacy Technologist (IAPP) | Developers and architects who build consent, rights and retention features; DPO's technical counterpart | Data protection by design and default [DPA s.41, p.27]; master §4.10.3 A | Paid: US$550 + US$250 maintenance fee (waived for IAPP members) | [IAPP CIPT](https://iapp.org/certify/cipt) | 1–5 |
| AI governance | **AIGP**, AI Governance Professional (IAPP) | AI product owner, architect, DPO, where the system uses AI | The ODPC AI lifecycle and governance duties [GN-AI pp.40–54] | Paid: US$649 member / US$799 non-member | [IAPP AIGP](https://iapp.org/certify/aigp) | 1–5 (if AI) |
| Accessibility | **CPACC** (foundation), **WAS** (Web Accessibility Specialist), **ADS** (Accessible Document Specialist) (IAAP); CPACC + WAS = **CPWA** | UX designers, front-end and mobile developers, testers; ADS for whoever produces PDFs | KS 2952 is mandatory (GIF p.166): clauses 10 and 12 (WAS), clause 11 documents (ADS) [KS2952 pp.42–80]. Applications open in windows (next: 6–20 January 2027) | Paid: CPACC US$510, WAS US$555 (US$100 less for members; check the Emerging and Developing Economy rate, CPACC US$170) | [IAAP applications](https://www.accessibilityassociation.org/professional-certification-applications) ([session dates](https://www.accessibilityassociation.org/exam-session-dates)) | 1, 2, 4, 5 |
| Database administration | **Azure Database Administrator Associate (DP-300)** (Microsoft; covers on-premises SQL Server too) or **EDB PostgreSQL Essentials / Advanced** | DBA | The DBA's Annex 9 duties (functions, triggers, complex SQL) and [HC 9.1.3.2, p.21] | Paid: Microsoft exam priced by country; EDB exams priced on its site | [Microsoft DP-300](https://learn.microsoft.com/en-us/credentials/certifications/resources/study-guides/dp-300); [EDB certification exams](https://www.enterprisedb.com/training/certification-exams) | 3, 4 |
| Records management | **CRM**, Certified Records Manager (ICRM) | Records management officer, records-system architect | Records capture, retention and disposal under ERM and ERMS [ERMS 7.17, pp.22–23] | Paid: US$100 application + a fee per exam part (6 parts) | [ICRM: applying for the exam](https://www.icrm.org/node/9) | 3, 4 |
| Business continuity and DR | **ISO 22301 Lead Implementer** (PECB) | Operations lead, BCP/DR owner | BCP/DR planning and testing (InfoSec 9.3); [DC 7.1.16, p.12]; [HC 9.1.6.2, p.23] | Paid: exam US$1,000 + certification US$500 (bundled with partner training) | [PECB ISO 22301 Lead Implementer](https://pecb.com/en/education-and-certification-for-individuals/iso-22301/iso-22301-lead-implementer) | 3, 4 |
| Enterprise architecture | **TOGAF Enterprise Architecture Foundation / Practitioner** (The Open Group) | Application Architect | Producing the Architecture Brief and the architecture views the GEA Architecture Review Board reviews (GEA pp.211–212) | Paid: Part 1 (Foundation) US$405–435; Part 2 extra | [The Open Group TOGAF certification](https://www.opengroup.org/certifications/togaf-certification-portfolio) | 4 (and 3 standalone) |
| Project management | **PMP** (PMI) or **PRINCE2** (PeopleCert) | Project Leader | [ITG 9.5(g), p.16]; [HC 9.1.5.2, p.23] (lists PMP and PRINCE2) names PMBOK and PRINCE2; Std 6.3.1.1–6.3.1.4 project management | Paid: PMP US$425–445 member / US$675 non-member (PMI raised fees on 6 Aug 2026; sources differ on the member fee, so confirm on pmi.org); PRINCE2 7 Foundation from US$701 (PeopleCert 2026 listing; regional prices vary) | [PMI PMP](https://www.pmi.org/certifications/project-management-pmp); [PeopleCert](https://www.peoplecert.org/) | 1–5 |
| Agile delivery | **PSM I**, Professional Scrum Master (Scrum.org) | Scrum Master or delivery lead | [ITG 9.5(h), p.16] recognises agile and Scrum; [HC 9.1.5.2, p.23] lists Certified ScrumMaster under the Systems & Applications Standard | Paid: PSM I US$200 | [Scrum.org PSM](https://www.scrum.org/courses/professional-scrum-master-training) | 1–5 |
| Service and change management | **ITIL 4 Foundation** (PeopleCert; ITIL Version 5 now also offered) | Operations, service desk, change manager | CAB and change control (Std Annex 9, p.143; InfoSec 11.13), incident handling and handover (D-43) | Paid: ITIL Foundation (Version 5) from US$690 | [PeopleCert ITIL](https://www.peoplecert.org/browse-certifications/it-governance-and-service-management/ITIL-1) | 3, 4 |
| Information security management | **CISSP**, Certified Information Systems Security Professional (ISC2) | Information Security Specialist, security lead | Broad security management across the system (InfoSec Standard). It complements CSSLP (development) and CISA (audit) above, and tenders often ask for "CISSP or CISA". It needs 5 years' paid experience in 2 of its 8 domains | Paid: US$749 exam (Americas list; set by region), plus an annual maintenance fee | [ISC2 CISSP](https://www.isc2.org/certifications/cissp) ([exam pricing](https://www.isc2.org/register-for-exam/isc2-exam-pricing)) | 1–7 |
| DevOps and CI/CD | **Azure DevOps Engineer Expert (AZ-400)** (Microsoft). AZ-400 **retires on 1 Feb 2027**; its successor is AZ-401, Agentic DevOps Engineer Expert. It needs AZ-104 or AZ-204 first | DevOps engineer | The CI/CD, supply-chain and release duties in each playbook's CI/CD section. Container security is covered by CKA/CKS above | Paid: about US$165 (US price; Microsoft sets it by country) | [Microsoft DevOps Engineer Expert](https://learn.microsoft.com/en-us/credentials/certifications/devops-engineer/) | 1–7 |
| Oracle SQL and database development | **Oracle Database SQL Certified Associate (1Z0-071)**, or its newer form **Oracle AI Database SQL Associate (1Z0-171)** (Oracle University) | Backend developers and DBAs on Oracle databases, including Oracle EBS and Fusion work in category 6 | Answers tenders that ask for "Oracle Certified" backend staff; SQL competence for the Annex 9 database duties (Std Annex 9, pp.134–147) | Paid: US$245 per attempt (US; set by country) | [Oracle University certification](https://education.oracle.com/) | 3, 6 |
| Data management and metadata | **CDMP**, Certified Data Management Professional (DAMA International) | Database and metadata engineer, data steward, data architect | Data governance, metadata, data quality and modelling, which the category 7 standards require (`Data-Analytics-Standards/`: DCAT, UN NQAF, UK Data Quality Framework) | Paid: US$311 per exam (US$300 + US$11 online proctoring); "pay if you pass" events through DAMA chapters | [DAMA CDMP exams](https://dama.org/certification/exams/) | 3, 4, 7 |
| BI dashboards | **Power BI Data Analyst Associate (PL-300)** (Microsoft) | BI developer, data analyst | The Power BI development stack of category 7: modelling, DAX, row-level security, accessible reports | Paid: about US$165 (US price; set by country) | [Microsoft PL-300](https://learn.microsoft.com/en-us/credentials/certifications/power-bi-data-analyst-associate/) | 7 (and 2 where dashboards are embedded) |
| Analytics engineering | **dbt Analytics Engineering Certification** (dbt Labs; exam version 1.11) | Analytics engineer, warehouse developer | The dbt/SQL warehouse stack of category 7: model structure, tests, contracts, documentation | Paid: US$200 | [dbt certification exam](https://www.getdbt.com/certifications/analytics-engineer-certification-exam) | 7 |
| Geographic information systems | **GISP**, Certified GIS Professional (GIS Certification Institute) | GIS specialist | The shared geospatial set (`Geospatial-Standards/`), in any category that uses spatial data. Tenders score a GIS specialist separately | Paid: US$200 portfolio review + US$250 exam in North America, US$300 elsewhere (applies in Kenya; confirmed 2026-12-04) + US$95 a year maintenance from year 2 | [GISCI: become a GISP](https://www.gisci.org/Want-to-be-a-GISP/Become-a-GISP) | Any category with spatial data |

Part B prices and links were checked on 2026-12-04, partly from third-party summaries where the issuer's page would not load. Confirm the price at checkout.

**C. Free options: certification, certificate of completion, or preparation only**

A **certification** is issued by a certifying body after you pass an assessment against a published standard, usually a proctored exam. It is time-limited and kept current through renewal or continuing education. The Human Capital Standard describes a professional as one "certified by a professional body … whose competence can usually be measured against an established set of standards" [HC 5.31, p.13] and treats accreditation as certification "for a particular period of time" [HC 5.1, p.10]. The strongest certifications are accredited to **ISO/IEC 17024**; ISC2, ISACA, IAPP, GIAC and CompTIA certifications are. A **certificate of completion** only shows that someone finished a course, even when the course ends with a quiz. It is evidence of training, not of certified competence.

**C1. Free certifications.** No accredited (ISO/IEC 17024) certification relevant to these playbooks is currently free to new candidates. ISC2's **Certified in Cybersecurity (CC)** was free under its One Million programme, which closed to new sign-ups on 20 May 2026. Holders of an unexpired exam code must sit the exam by **31 December 2026**; after that CC is paid ([ISC2 programme notice](https://www.isc2.org/insights/2026/04/one-million-certified-cyber-conclusion)). Two issuers offer free exams that they call certifications. Neither is accredited, and both carry little weight in procurement, so treat them as a low-cost first step and not as a substitute for Part B:

| Free certification | What makes it weaker | Why it matters | Link | Playbooks |
|---|---|---|---|---|
| **Scrum Fundamentals Certified (SFC)** (SCRUMstudy) | Free webinar and exam; 40-question **unproctored** exam; lifetime validity, no renewal; not accredited | A free entry point to agile/Scrum, which [ITG 9.5(h), p.16] recognises; [HC 9.1.5.2, p.23] asks for any globally acceptable PM standard. PSM I remains the recommended credential | [SCRUMstudy SFC exam](https://www.scrumstudy.com/Classes/SFC-Exam) | 1–5 |
| **freeCodeCamp certifications** (e.g. Responsive Web Design, JavaScript, Relational Databases; Certified Full Stack Developer capstone) | Free; the newer certifications use an exam in freeCodeCamp's own environment and are valid 3 years; not accredited. Confirm the capstone exam is free before relying on it | Free, assessed proof of front-end and full-stack basics for junior developers (Playbooks 2 and 4) | [freeCodeCamp curriculum](https://www.freecodecamp.org/learn) | 2, 4 |

**C2. Free certificates of completion (not certifications)**

| Free certificate | Type | Cost | Why it matters | Link | Playbooks |
|---|---|---|---|---|---|
| **Developing Secure Software (LFD121)** (OpenSSF / Linux Foundation) | Free course with a **free certificate of completion** (valid 2 years) after a final exam | Free | Secure design, implementation and verification for every developer; a no-cost alternative to Security+ for the developer baseline (InfoSec 7.1.11) | [OpenSSF LFD121](https://openssf.org/training/courses/) | 1–5 |
| **Digital Accessibility Foundations** (W3C WAI, on edX) | Free course; verified certificate optional (US$99) | Free (audit) | WCAG and the principles behind KS 2952; preparation for CPACC. Check the course is still open on edX | [W3C WAI Digital Accessibility Foundations](https://www.w3.org/WAI/courses/foundations-course/) | 1, 2, 4, 5 |

**C3. Free preparation (no credential)**

| Free resource | Type | Cost | Why it matters | Link | Playbooks |
|---|---|---|---|---|---|
| **Web Security Academy** (PortSwigger) | Free labs; no certificate | Free | All the material for the BSCP exam; web and API attack labs for testers (Playbooks 2–3) | [PortSwigger Web Security Academy](https://portswigger.net/web-security) | 2, 3, 4 |
| **OWASP MASVS and MASTG** | Free standard and testing guide; no certificate | Free | The mobile verification profile in Playbook 1 §10; preparation for GMOB | [OWASP MASVS and MASTG](https://mas.owasp.org/) | 1, 4 |
| **ISTQB syllabi and sample exams** | Free downloads | Free | Preparation for CTFL, CT-MAT and the security test modules | [ISTQB syllabi](https://istqb.org/certifications/) | 1–5 |
| **Scrum.org Open Assessments** | Free practice tests; no certificate | Free | Preparation for PSM I | [Scrum.org Open Assessments](https://www.scrum.org/open-assessments) | 1–5 |

**Not counted as certifications:** Microsoft Applied Skills (lab-based credentials that Microsoft itself says do not replace certifications) and Fortinet's free fundamentals path (being replaced, and network-focused).

**Not listed on purpose:** Google retired its Associate Android Developer exam, and Apple's Swift certifications (Certiport) are aimed at students. For mobile, rely on GMOB, ISTQB CT-MAT and demonstrated MASVS work instead. PCI DSS certifications are needed only if the system itself stores, processes or transmits card data; the playbooks route payments through an approved gateway, so they are not listed.

### 4.12 Tender kit: staffing roles and the compliance matrix

Government ICT tenders usually set two things this kit can answer directly:
- **named expert roles**, each with a minimum number, qualification, years of experience and key responsibility;
- a **page-referenced compliance matrix**: for every technical requirement, comply or not, the product and version proposed, and where the evidence is.

Use this section from either side:
- **The MCDA** writes the terms of reference (TOR) and evaluates bids.
- **A vendor** writes the response.

The staffing goes into the project plan (D-06), and the requirement IDs carry into D-03 and the traceability matrix (D-24).

**A. Typical TOR roles mapped to this kit**

| TOR role | Qualification typically asked | Where the kit covers the duty | Certifications in §4.11 |
|---|---|---|---|
| Project Manager / Team Lead | Master's degree; PMP or PRINCE2; about 10 years leading national ICT projects | This playbook §2–§3 (milestones, the 58 documents), the tracker, Playbook 4 §6 (team and governance) | PMP or PRINCE2; PSM I for agile delivery |
| Lead Software Architect | Bachelor's degree; TOGAF or equivalent; about 8 years in design and architecture | GEA principles and architecture review (§4.9); D-04; each category playbook's reference architecture | TOGAF |
| Backend Developer | Bachelor's degree; "Oracle Certified or equivalent"; about 5 years | Category 3 (Playbook 3, its standards and development playbooks); `Backend-Standards/` | Oracle SQL Associate (1Z0-071/1Z0-171), or the certification for the chosen database; CSSLP for the lead |
| Frontend Developer | Degree in UI/UX or computer science; React or Angular; about 5 years | Category 2 (Playbook 2); `Web-Standards/Development/` (React-Nextjs, Angular, Vue) | IAAP CPACC/WAS (accessibility); Security+ or the free LFD121 as the security baseline |
| API Integration Engineer | Bachelor's degree; middleware or API certification preferred; about 5 years | Playbook 3 §7 (API design) and §8 (Annex 8, GIF); Playbook 4 §8 (the contract); `Backend-Standards/API-and-Data-Formats/` | BSCP (API security testing). No vendor-neutral integration certification exists, so use the chosen gateway or middleware vendor's own |
| Database and Metadata Engineer | Degree in IT or data science; DBA or metadata certification; about 5 years | Playbook 3 §6 (database standards); category 7 standards (`Data-Analytics-Standards/Metadata-and-Catalogues/`, data quality) | CDMP (metadata and data management); DP-300, EDB PostgreSQL or Oracle (DBA) |
| Information Security Specialist | Degree in cybersecurity or IT; CISSP or CISA; about 5 years in access control, identity and encryption | The InfoSec Standard; each playbook's security section; §4.10 (Kenyan law) | CISSP; CISA; CSSLP; ISO/IEC 27001 Lead Implementer |
| DevOps Engineer | Degree; DevOps certification preferred; about 5 years in CI/CD | Each playbook's CI/CD and supply-chain section | AZ-400 (AZ-401 from 2027); CKA then CKS |
| QA and Testing Lead | Degree; ISTQB or equivalent; about 5 years in QA and UAT | Each playbook's testing section; D-24 | ISTQB CTFL plus the specialist modules |
| Training and Capacity Building Expert | Degree in IT or education technology; a trainer certification, TOT or ITIL optional | Training plan (D-39) and training delivery evidence (D-46); handover (D-43) | ITIL 4 Foundation. There is no widely recognised vendor-neutral trainer certification, so accept a national TOT certificate and label it as a certificate (§4.11 C) |
| GIS Specialist | GIS degree or equivalent | The shared geospatial set (`Geospatial-Standards/`) | GISP |
| Data / BI Analyst (category 7) | Degree; BI tool certification | Category 7; `Data-Analytics-Standards/Development/` | PL-300; dbt Analytics Engineering; CDMP |

**B. Staffing rules to respect**

1. **Do not dilute distinct roles.** If one person is proposed for two roles, map that person to each role explicitly, and show the time each role gets in D-06. Many TORs forbid merging the roles they score separately.
2. **Evidence for every scored position:**
   - the CV, with dated projects;
   - copies of degrees and certifications, showing the **expiry date** of each;
   - referees;
   - for government staff, ICTA accreditation (§4.11 A).
3. **Label credentials correctly.** A certification (assessed and time-limited) is not a certificate of completion (§4.11 C). Do not present one as the other.
4. **Credentials must be current on the bid closing date,** and the vendor must be ICTA-accredited in the right category (§4.11 A).

**C. Compliance matrix template**

Keep the matrix as a spreadsheet, one row per requirement. Use the **TOR's own requirement IDs**, and carry them into D-03 and D-24 so evaluation, build and testing trace to the same IDs.

| Req. ID | Requirement (TOR section, page) | Response | Proposed product and version | How it is met | Evidence (document, section, page) | Kit reference | Deviation or clarification |
|---|---|---|---|---|---|---|---|
| *as in the TOR* | *the requirement, quoted or summarised, with TOR § and page* | Comply / Partly comply / Do not comply | *name and exact version* | *one or two lines* | *for example: Technical proposal §5.2, p.31; draft D-04 §6* | *the playbook section and the standards file and page, for example `[Backend-Standards/... ASVS 5.0.0 ..., p.N]`* | *required for every "Partly" or "Do not"* |

Rules for the matrix:
- **Every "Comply" names a page** where the evaluator can check it. A claim without a page reference scores as unsupported.
- **"Partly comply" and "Do not comply" need a deviation.** State what is offered instead, and why it is equivalent or better.
- **Name the exact product version, and check it is supported** for the contract period. The `SOURCES.md` files record the versions current when the standards were downloaded; re-check them on the bid date.
- **For security, accessibility, privacy and interoperability requirements, cite the standard:** for example ASVS level, WCAG 2.2 AA with KS 2952, the DPA section, GIF/Annex 8. This is the same citation style the playbooks use.

## 5. Annex 9: System Governance Standard (the coding rulebook, pp.134–147)

This is mandatory for development teams and contractors working on mission-critical applications.

**General**
- Objectives: clear purpose, simplicity, ruggedness, on time, reliability, efficiency, low cost, conformance to standards, clear user and technical documentation.
- Every production system has a designated Owner and Custodian.
- **Separate production, development and test environments.** Developers and testers have no access to production. InfoSec 7.2 says the same and routes all changes through change management. InfoSec 11.10 requires **masking, pseudonymisation or anonymisation** of personal data used outside production.
- **Source code** is held centrally with access on business need, updated only through authorised change control, and every access is audit-logged. Program source is not kept on operational systems where possible (InfoSec 11.2.1–11.2.7).
- The Application Architect reviews at SDLC checkpoints. **Formal authorization that the Standards are met is required before release** (D-36).
- Capture security and privacy requirements throughout, and reflect them in the PIR.
- Prioritise requirements with **MoSCoW** (Must, Should, Could, Won't).

**Requirements:** document the current situation, new needs, assumptions, out-of-scope items, integration points, data storage and retention, legislative, contractual, security and privacy needs, confidential data, roles, audit logging, reporting and training. Walk through with users and peers, then get user sign-off.

**Analysis:** check each requirement for traceability, consistency, testability and architectural feasibility. Also cover interfaces, testing, privacy and security, data, acceptance (migration validation, quality, performance, usability), and operations (usage, dependencies, growth, access tools, maintenance).

**Design:** tasks, pages, reports, common modules, control logic, database access, feeds and exports, performance, backup and recovery, exception handling, architect sessions, final walkthrough, testing considerations. **Deliverables:** design document, work schedule, coding specifications, transition docs for Operations.

**Coding**
- "SQL and .NET are the standard development platforms." **Stored procedures for all DB access.** Client-side code is kept to a minimum and only with approval from the Application Architect and BSA (D-17). The aim is to prevent injection.
- Code goals: maintainability, dependability, efficiency, usability. Add **secure coding** appropriate to the language, verified by mechanisms such as reviews and static analysis, and developers able to prevent, find and fix vulnerabilities (InfoSec 7.1.4, 7.1.6, 7.1.10, 7.1.11).
- DBAs authorise and create functions and triggers. Team Leads own user controls.
- **Every code module contains:**
  - name
  - purpose
  - brief description
  - original author
  - original implementation date
  - a **change control list**: date, author, ticket or project number, description, sample execute statement
  - inline comments on variables at declaration
  - comment blocks on complex logic
- With every change: create or update the unit test docs, help docs and technical docs.
- Follow naming conventions. Avoid hard-coding; if it can't be avoided, get **BA approval in writing** (D-14).
- **Code walkthrough before promotion to QA or production**, with the BSA and a Team Lead, plus a DBA for complex SQL (D-16).
- SQL templates include session info that identifies who reads or changes data (except non-sensitive drop-down lists). Batch runs are marked as batch.

**Testing:** every change is tested and documented. Security testing includes regression, acceptance and **penetration tests** (InfoSec 7.1.5). APIs also need conformance tests and interoperability certification before go-live (GIF pp.64, 69). At minimum, a signed record from the analyst and primary user. Involve Operations. Say which type of test (unit, regression, load, UAT); what is and isn't tested; participants; prerequisites; pass/fail criteria; steps and schedule. **Deliverables:** test logs, issues log, summary, sign-offs (BSA, system owner, testers).

**Implementation plan:**
- Communication to users, IT support, the CAB, Operations, infrastructure (backups) and client services.
- Dates, tasks, owners, dependencies, risks and contingency.
- Data imports; configuration (security roles, secure repositories, scheduled backups); training; validation of function and data with scripts.
- Length of the stabilization period.

**Go-live decision:** team and stakeholders agree on the plan and on everything completed and tested (D-48).

**Post-implementation:** stabilization covers fixes to in-scope items only; new features become enhancement requests. Keep an issues log: Level 1 goes to the project team, Level 2 becomes Operations tickets. Close with a closure report (lessons and milestones), a closure meeting and a signed completion report.

**Checklists (pp.145–147).** Use them at each walkthrough.
- *Specification:* sysadmin functions, error handling, phases with verifiable outcomes, precise references. For interfaces: data, maximum load, security, operations, training, migration, peer and architect walkthroughs, user sign-off, reporting.
- *Design:*
  - The design is as simple as possible and traceable to the requirements (nothing unspecified added).
  - Assumptions, decisions and alternatives are documented.
  - Components are reusable and module interfaces are defined (name, parameters, types, return, pre- and post-conditions).
  - Data structures are hidden behind access functions. Algorithms are justified.
  - The UI is modular. Input, I/O, storage and error-handling strategies are described, and error messages are managed as one set.
  - Buy-vs-build is decided, the design is open to future change, and it is neither over- nor under-designed.
  - The architecture is coherent and independent of machine and language. Transition instructions for Operations are included.
- *Coding:* every untrusted input is checked, **validation happens on the server side**, stored procedures are used for data access, **modules are no more than about 4 pages**, naming conventions are followed, headers have purpose, description, author, date and change log with ticket numbers, there is a sample execute, unit tests are documented and repeatable, and comments match the code.
- *Testing:* test cases identified with pass/fail criteria; page and report filters tested; filter input trimmed; every valid option tested; invalid data tested; **security tested by changing roles**.

**Appendix 1, critical systems:** IFMIS, eCitizen, IPPD, IPRS, the ID system, GDC applications, CCP applications, government e-mail. Critical apps must be run by ICTA-accredited staff.
**Appendix 2, SDLC outputs:** project definition → user requirements (written user approval) → high-level design (written sponsor approval) → detailed design (preliminary implementation plan, spec approval) → build (prototype, updated system test plan, preliminary implementation plan, unit test scripts and results) → testing (system, integrated, UAT, pilot; written sponsor and user-group approval) → implementation and training → post-implementation (written sponsor approval, KPIs, periodic reviews).

---

## 6. Module header template (D-12, adapt per language)

Fields required by the Standard: 1–11. Recommended: 12–19.

| # | Field | # | Field |
|---|---|---|---|
| 1 | Module name | 11 | Sample execute statement |
| 2 | Purpose | 12 | Commit or tag reference |
| 3 | Brief description (business rule IDs, inputs and outputs) | 13 | Module ID and design reference (D-05) |
| 4 | Original author | 14 | Requirement IDs implemented (D-03) |
| 5 | Original implementation date (yyyy-mm-dd) | 15 | Current version (SemVer) |
| 6 | Change: date | 16 | Owner or team |
| 7 | Change: author | 17 | Error codes and security notes (D-05, D-10) |
| 8 | Change: ticket or change ID (D-08) | 18 | Unit test reference (D-15, D-11) |
| 9 | Change: reason | 19 | Hard-coding approval ref (D-14) |
| 10 | Change: description | | |

```ts
/**
 * Module name : LeaveApprovalService
 * Purpose     : Apply approval rules to leave requests.
 * Description : Approves/rejects a request for the caller's own department only (BR-012);
 *               writes an audit record for every decision.
 * Original author : <name or account>
 * Original implementation date : yyyy-mm-dd
 * Design ref : D-05 PRG-014     Requirements : REQ-031, REQ-032
 * Unit tests : UT-014           Hard-coding approval : none
 * Sample execute : await new LeaveApprovalService(repo).decide({ requestId: 42, approve: true })
 *
 * CHANGE CONTROL LIST
 * Date       | Author | Change ID | Reason | Description
 * yyyy-mm-dd | <name> | CR-0007   | <why>  | <what changed: lines/rule/field>
 */
```

---

## 7. Applying the Standard to a modern or mobile stack

> This section is the short summary. The detailed rules for each category are in [Playbook 1 (Mobile)](PLAYBOOK-1-Mobile-App.md), [Playbook 2 (Web Frontend)](PLAYBOOK-2-Web-Frontend.md), [Playbook 3 (Web Backend)](PLAYBOOK-3-Web-Backend.md), [Playbook 4 (Full Stack)](PLAYBOOK-4-Full-Stack.md) and [Playbook 5 (Desktop)](PLAYBOOK-5-Desktop-App.md).

Annex 9 assumes SQL/.NET, stored procedures and minimal client code. The course (p.69) instead leaves the language to the team as long as it supports interoperability and open standards. For a mobile app, React/Node, Flutter or similar:

1. **Record a coding-standards deviation decision (D-18)** for the platform and data-access approach, for example ORM or API instead of stored procedures. Cite course p.69 (free choice of language within interoperability and open standards) together with the four-tier and separation-of-logic guidance (course pp.8–9) as the rationale. The Head of ICT decides; Internal Audit/QA reviews. Use the ADR format: context, decision, consequences.
2. **Get client-side coding approval (D-17).** A mobile or SPA client is client-side code by definition. Get approval from the Application Architect and BSA, and keep all validation and authorization on the **server**. Keep no secrets in the app (CWE-798, Twelve-Factor config).
3. **Keep the Standard's intent** even when the mechanism differs:
   - session identity attached to every data read and write (server-side audit log)
   - module headers and change lists in every source file
   - modules of about 4 pages or fewer
   - documented, repeatable unit tests
   - walkthroughs before merge or promotion
   - separate dev, test and prod environments with no developer access to production
4. **Security and privacy:** OWASP ASVS (server/API) and **OWASP MASVS** (mobile) in D-10, role-based tests (Standard p.147), and the Kenya Data Protection Act 2019 (DPIA, breach notification within 72 hours, data minimisation). Publish a vulnerability disclosure contact (10.3.10). Size the controls by data classification (GIF pp.112–113), run a **DPIA for every new system handling personal data** (GIF p.108), and meet InfoSec 7.1, 10.4, 11.14 and 12. Build the privacy features the law requires (§4.10.3 A–B):
   - a privacy notice before collection [DPA s.29, p.20];
   - granular consent with a stored consent record [GN-CON pp.6–9];
   - rights workflows with timers: access in 7 days, erasure in 14, portability in 30, in machine-readable form [DPGR rr.9–12, pp.8–10];
   - retention schedules [DPGR r.19, p.13];
   - age verification and parental consent where users may be under 18 [DPA s.33, p.23];
   - encryption at rest and in transit, with managed keys [GN-PET pp.22–23];
   - **all code, identifiers, comments, database fields and system messages in English** [ERP 6.1.2.6(f), p.17].
5. **Integration:** REST with JSON (and XML where a partner needs it), described in **OpenAPI 3.x** and registered in the Government API Catalogue (GIF pp.40, 63–64). **TLS 1.3** and OAuth2/OIDC through API gateways (GIF p.40). Integrate through the GIP, never point-to-point (GIF p.54). Encryption at rest; per-app read-only keys where possible; retry → user error → support alert; integration logs with volumes and timestamps; no secrets in URLs (InfoSec 10.4.4).
6. **Architecture and availability:** keep the app (client tier) thin over a presentation/API tier, an application tier and a persistence tier (course pp.8–9). Apply GEA's **reuse before buy, shared platforms first, API-led and mobile-first** principles (GEA pp.127–128). Keep data in Kenya (GEA p.142) and host per InfoSec 7.3. Design for the course's 99.999% availability target and for updates that don't need a developer each time (for example over-the-air or config-driven updates), and handle errors gracefully with no crashes.
7. **Traceability:** link requirement IDs (D-03) to code headers, tests (D-11, D-15, D-24) and change IDs (D-08, D-12). A PR or commit convention (Conventional Commits plus the change ID) makes the D-12 change entries easy to produce.

---

## 8. Starting a new project with this playbook

1. Copy the source files (the Standard, the course, the two workbooks, and the GIF, GEA and Information Security Standard PDFs), the whole `Kenya-Standards/` folder and this playbook into the new project root. **Re-check icta.go.ke/standards** for newer editions of every ICTA document (compare the SHA-256 above for the Standard). Also check odpc.go.ke for new guidance notes and Kenya Law for amendments to the Acts and Regulations (see §10).
2. Start from the blank `Documentation_Tracker.xlsx`: every row is *Not started* and no dates are set. Enter the milestone dates on **Settings**, replace the role names with real people, and set each status as documents are actually approved. Never copy statuses over from another project.
3. Choose the track (prototyping, traditional or vendor) and get the manager's decision recorded. Identify the project's category (mobile, web frontend, web backend, full stack, desktop, ERP or data and analytics), and note whether it uses spatial data (if so, the shared geospatial set also applies). Copy in the matching category playbook, together with its standards and development playbooks (see "Reading order" at the top). The team reads all four before any code is written. A mobile or web-frontend project must name its backend. A desktop project must state whether it stands alone (all data on the device) or name its backend. An ERP project must name the platform and state what is configured and what is custom-built. A data and analytics project must name its data sources, the data owner of each, and the Data Sharing Agreement or other lawful basis for every source that holds personal data [DSC 3.5, pp.10–12].
4. Mark D-17, D-18, D-28, D-29, D-40 to D-42, D-44 and D-49 as *Not applicable* (with a reason) or in scope.
5. Confirm the baseline (D-01 to D-05) exists. **Coding starts only from an approved Detail Design (D-05).**
6. Set up the change register (D-08) before the first baseline. Every later code change cites a change ID.
7. Agree the module header template (D-12) and the deviation decisions (D-17, D-18) **before** the first line of code.
8. **Architecture compliance (GEA pp.211–212):** major ICT projects submit an **Architecture Brief** to the Architecture Review Board (ARB). The ARB assigns a Full or Delegated review path and issues a decision: Approved, Approved with Conditions, or Rejected. Under Full review it also reviews at milestones such as pre-deployment. Request a formal **dispensation** for any exception, for example non-private-cloud hosting. File the decisions with D-04 and D-18.
9. **Before design is frozen:**
   - classify every data element (GIF pp.112–113; InfoSec 9.2) in D-20;
   - complete a **DPIA** (GIF p.108);
   - get **Data Sharing Agreements and semantic approval** for each integration (GIF pp.41, 57–59);
   - confirm hosting against InfoSec 7.3 and Kenyan residency (GEA p.142), the Cloud Standard [CLOUD 6.2–6.13, p.12] and the strategic-interest localisation rule [DPGR r.26, p.17].
10. Request the D-35 "approval template" from ICTA. The Standard mentions it, but neither the Standard nor the course includes it.
11. **Kenyan compliance triggers (§4.10.2).** At Gate 0, record in D-10 which triggers apply: personal data, children, AI, biometrics, strategic-interest data, e-signatures, CA licensee, ERP, migration. This fixes which rows of §4.10.3 become requirements (D-03) and tests (D-24). Then:
    - **Submit the DPIA to the ODPC at least 60 days before personal-data processing starts** [GN-DPIA 9.B, p.10]. Count back from the go-live date in the plan (D-06).
    - Confirm that the MCDA and every processor, including the vendor and cloud provider, are registered with the ODPC [DPA s.18, p.15; DPRR Third Schedule, p.13]. Confirm the vendor is ICTA-accredited [ITG 11.4.4, p.19].
    - Put a Data Sharing Agreement in place for each personal-data integration [DSC 3.5, pp.10–12].
    - Agree escrow, source-code ownership and exit terms [ERP 6.1.2.4–6.1.2.5, pp.14–16] in D-49.
    - Write the 24-hour NC4 and 72-hour ODPC notification steps into the incident runbook (D-42) [CMCA s.40, p.30; DPA s.43, p.29].

---

## 9. Tooling used in this workspace (optional, reusable)

- **graft** (`@nanonets/graft`, v0.30.1 latest as of 2026-12-03) is a code graph and MCP server. To initialise in a repo without touching user-level config: `graft init --no-agents --no-global --just-me`, then `graft build` once there is code.
- **ECC** (`ecc@ecc` Claude Code plugin, v2.2.3 latest as of 2026-12-03). To enable per project: `claude plugin install ecc@ecc --scope local`. Once the stack exists, run `/project-init` for a dry-run onboarding plan. ECC's "Fact-Forcing Gate" hook asks for a short statement of intent before the first Bash command or file write in a session.

---

## 10. Caveats

- GIF and GEA are 2025 editions and may be revised sooner than the Standard. GIF's own text is not fully consistent: TLS 1.3 on p.40 but "TLS 1.2/1.3" in the catalogue (p.163); "OpenAPI 3.x" on p.40 but "v3.1" on p.68. Follow the stricter reading (TLS 1.3 preferred, 1.2 minimum; OpenAPI 3.1) unless the national API gateway says otherwise.
- Page numbers for the Standard, the course and GIF are PDF page numbers; GEA references use printed page numbers; InfoSec is cited by clause. Before quoting in an audit file, check the wording against the source page.
- Requirement levels and owner roles in the workbooks are the preparer's reading of the Standard, and many owners are suggestions.
- [PRACTICE] items are good practice, not Kenyan requirements. [LAW] items need checking against current legislation.
- The course and the Standard differ in places: language choice, stored procedures and module headers (Annex 9 vs course p.69), stabilization length, and REST vs JSON/SOAP. The Standard governs. Record which reading the project follows.
- The Standard has internal inconsistencies, for example two in-house development clauses (6.3.1.12 and 6.3.1.14) and change thresholds given in both $ and KSh (6.3.1.31). Note the interpretation used in your project.
- **`Kenya-Standards/` currency (as of 2026-12-03):**
  - The Computer Misuse and Cybercrimes Act copy is the **2018 Gazette text**. Kenya Law shows a later revision (Nov 2025) that includes amendments, so check the current text of ss.18, 40, 41 and 43 before citing them in a contract or audit file.
  - Several ODPC guidance notes are dated November 2026 (AI, Emerging Technologies, PETs) and may be revised quickly.
  - The ERP Standard (April 2026) is a 1st edition.
- **Not obtained, still to check manually:**
  - the Computer Misuse and Cybercrimes (Critical Information Infrastructure and Cybercrime Management) Regulations 2024 (LN 44/2024), which matter if the system may be designated CII under CMCA ss.9–13 (pp.14–16);
  - the Persons with Disabilities Act 2025;
  - the KICA (Electronic Certification and Domain Name Administration) Regulations 2010, which govern e-signature certification under KICA s.83O.
  
  The download sites blocked automated access.
- **Scanned PDFs.** Three ODPC documents (Data Sharing Code, Consent, DPIA) are scanned images with no text layer. They were read visually and cited by PDF page. Run OCR before searching them.
- **§4.10 is an engineering reading of legal texts.** Before relying on it for a legal position, have the DPO or legal counsel confirm it, especially on lawful basis, localisation and notification duties. Where a law and an ICTA standard differ, the law prevails. Where two ICTA standards differ, follow the stricter one and record the choice in D-18 (see §4.10.4).
