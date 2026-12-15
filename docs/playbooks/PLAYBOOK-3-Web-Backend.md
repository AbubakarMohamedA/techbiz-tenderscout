# Playbook 3: Web Backend

**Building a government backend (APIs, services, database, integrations and batch) under ICTA.6.003:2023, from approved blueprint to closure**

| | |
|---|---|
| **Category** | 3. Web backend: server-side application, APIs, business rules, database, integrations, scheduled and batch jobs |
| **Stands alone?** | **Yes.** A backend can be delivered on its own when its consumers are other systems: inter-agency APIs through the GIP, partner integrations, batch interfaces, or an existing frontend. It is also the foundation that [Playbook 1 (Mobile)](PLAYBOOK-1-Mobile-App.md) and [Playbook 2 (Web Frontend)](PLAYBOOK-2-Web-Frontend.md) depend on. If the project also delivers a user interface, use [Playbook 4 (Full Stack)](PLAYBOOK-4-Full-Stack.md). |
| **Governing standard** | **ICTA.6.003:2023**: 6.3.1 (pp.13–27), **Annex 8 System Integration** (pp.131–133), **Annex 9 Coding Standards** (pp.134–147) |
| **Course material** | `SYSTEMS AND APPLICATIONS STANDARD COURSE.pdf`, especially pp.8–9, 13, 61–62, 69–71 |
| **Companion files** | `ICTA-Systems-Applications-Playbook.md` · `Documentation_Tracker.xlsx` · `Document_Specifications.xlsx` · companion ICTA documents in the project root: `Government Interoperability Framework GIF 2025.pdf`, `Government Enterprise Architecture GEA 2025.pdf`, `Information Security Standard 2023.pdf` · Kenyan standards, laws and regulator guidance in `Kenya-Standards/` (33 PDFs; mapped in master playbook §4.10) · [`PLAYBOOK-3S-Web-Backend-Standards.md`](PLAYBOOK-3S-Web-Backend-Standards.md) (standards playbook: the `S3-…` requirements from OWASP, NIST, IETF, OpenAPI, SLSA and CycloneDX, and the go-live checklist) · [`PLAYBOOK-3D-Web-Backend-Development.md`](PLAYBOOK-3D-Web-Backend-Development.md) (development playbook: how the code is written in Laravel, Node.js (Express/NestJS) and Django) |
| **Playbook version** | 1.5, 2026-12-13 (1.1 added `Kenya-Standards/` citations; 1.2 added certifications with registration links; 1.3 adds CISSP, DevOps, data and GIS certifications to match the master tender kit, §4.11–4.12; 1.4 puts the Standard and ICTA documents above Kenyan law in §2, matching the kit, and links the standards playbook 3S; 1.5, 2026-12-13, remediation R16, decision P-30: the 20% rate-limit burst may be enforced at the API gateway, §7.2) |

> **Citation key.** *Std* = the Standard (PDF page = printed page). *Course* = course PDF page. *GIF* = ICTA GIF:001:2025 Government Interoperability Framework, 3rd ed. (PDF page). *GEA* = ICTA GEA:001:2025 Government Digital Enterprise Architecture, 3rd ed. (printed page). *InfoSec* = ICTA-3.003:2023 Information Security Standard (clause). The master playbook §4.9 explains how these three documents connect to the Standard. **Kenyan keys** (citations in square brackets, for example `[DPA s.43, p.29]`) use the keys defined in master playbook **§4.10.1**, which also gives each file's path under `Kenya-Standards/`. Those pages are PDF pages; Acts are cited by section (s.), regulations by regulation (r.):

> | Key | Document | Key | Document |
> |---|---|---|---|
> | DPA | Data Protection Act 2019 | DPGR | Data Protection (General) Regulations 2021 |
> | DPRR | DP (Registration) Regulations 2021 | DPCR | DP (Complaints Handling and Enforcement) Regulations 2021 |
> | GN-CON / GN-DPIA / GN-CHD / GN-BIO / GN-AI / GN-ET / GN-PET / GN-XB / GN-DPO / GN-POL / GN-PS / GN-REG | ODPC guidance notes: Consent, DPIA, Children's Data, Biometric Data, AI, Emerging Technologies, Privacy-Enhancing Technologies, Cross-border Transfers, DPOs, Data Protection Policies, Public Sector, Registration | DSC | ODPC Data Sharing Code 2025 |
> | CMCA | Computer Misuse and Cybercrimes Act 2018 | KICA / KICA-CP | Kenya Information and Communications Act (Rev. 2020) / Consumer Protection Regulations 2010 |
> | COP | CA Child Online Protection and Safety Guidelines | ATI / ATI-R | Access to Information Act 2016 / (General) Regulations 2023 |
> | CLOUD | ICTA-8.003:2023 Cloud Computing Standard | ERP | ICTA.6.1.001:2026 ERP Systems Standard (Annex 3 and 4 adopted for all government APIs and data) |
> | ERM / ERMS / DIG | ICTA Electronic Records Management, ERMS (functional requirements) and Digitization of Public Records Standards | DC / NET | ICTA Data Centre and Networks Standards |
> | HC / ITG | ICTA Human Capital and IT Governance Standards | KS2952 | KS 2952-1/-2:2022 Accessibility (for generated documents and developer portals) |

**Must / shall** = required; **should** = guideline, and a departure needs a recorded decision.

---

## Contents

1. [Purpose and scope](#1-purpose-and-scope)
2. [Order of authority](#2-order-of-authority)
3. [Gate 0: entry criteria before any code](#3-gate-0-entry-criteria-before-any-code)
4. [Reference architecture](#4-reference-architecture)
5. [Technology decision and the Annex 9 position](#5-technology-decision-and-the-annex-9-position)
6. [Database standards](#6-database-standards)
7. [API design and lifecycle](#7-api-design-and-lifecycle)
8. [Integration (Annex 8 and GIF)](#8-integration-annex-8-and-gif)
9. [Environments, hosting and infrastructure](#9-environments-hosting-and-infrastructure)
10. [Repository, branching, versioning and module headers](#10-repository-branching-versioning-and-module-headers)
11. [Coding standards](#11-coding-standards)
12. [Security](#12-security)
13. [Privacy, data protection and records](#13-privacy-data-protection-and-records)
14. [Availability, resilience and performance](#14-availability-resilience-and-performance)
15. [Observability, logging and audit](#15-observability-logging-and-audit)
16. [Testing](#16-testing)
17. [CI/CD and software supply chain](#17-cicd-and-software-supply-chain)
18. [Release and deployment](#18-release-and-deployment)
19. [Operations, stabilisation and maintenance](#19-operations-stabilisation-and-maintenance)
20. [Phase-by-phase build plan](#20-phase-by-phase-build-plan)
21. [Definition of Done](#21-definition-of-done)
22. [D-documents: applicability for a backend](#22-d-documents-applicability-for-a-backend)
23. [Common mistakes](#23-common-mistakes)
24. [References](#24-references)

---

## 1. Purpose and scope

This playbook tells a backend team what to build, how, and with what evidence once the **Detail Design (D-05) is approved**.

**In scope:**
- REST APIs (and, where approved, event, gRPC or SOAP interfaces);
- business rules and workflow;
- the database: schema, stored procedures, migrations;
- integrations with other systems and shared government platforms;
- scheduled and batch jobs;
- hosting, infrastructure-as-code and operations tooling;
- any back-office **admin API**. An admin *user interface* falls under Playbook 2 rules.

### Why a backend can stand alone

Annex 8 defines integrations as a first-class deliverable "with in-house enterprise applications as well as commercial off the shelf enterprise systems" (Std p.131). GIF requires that "all new digital services must expose APIs as primary integration interfaces" (GIF p.63, API First). GEA requires that "all new applications must expose business functions and data through secure, well-documented APIs" (GEA p.128). A backend whose consumers are machines is therefore a complete, deliverable system.

**When the backend stands alone, "users" are systems and their operators.** Requirements, UAT and training then centre on:
- consuming-system owners;
- the API contract;
- a developer portal or sandbox (GIF p.64);
- operations staff.

§22 explains how each D-document applies.

---

## 2. Order of authority

When sources disagree, follow this order and record the conflict in the decision log (D-18 for coding-standards, platform and architecture deviations; D-17 only where client-side logic is involved).

1. **ICTA.6.003:2023**: Annex 8 and Annex 9 apply in full to a backend.
2. Other ICTA standards that the Standard and GEA make mandatory: ICTA InfoSec ICTA-3.003:2023, GIF and GEA:001:2025. These are mandatory for APIs, integration and hosting. Also the ICTA standards in `Kenya-Standards/ICTA/` that bind a backend: **ERP Annex 3 and 4** (API design, security, logging, errors and reference data, adopted for all government APIs; master §4.10), **Cloud Computing**, **Data Centre** and **Networks** (hosting, availability, logging), the **records standards** (ERM, ERMS, DIG), IT Governance and Human Capital. Where two ICTA standards differ, follow the stricter and record it in D-18 (master §4.10.4).
3. Kenyan law: Data Protection Act 2019 and its three 2021 Regulations (including localisation, [DPGR r.26, p.17]); Computer Misuse and Cybercrimes Act 2018 and CII Regulations 2024 (not in `Kenya-Standards/`); Kenya Information and Communications Act (Part VIA e-records and e-signatures); Access to Information Act 2016 and Regulations 2023; sector law; Public Archives and Documentation Service Act (records). The texts in force are in `Kenya-Standards/ODPC/`, `NC4/`, `CA/` and `Laws/`.
4. Regulator guidance: the ODPC guidance notes and Data Sharing Code, and the CA Child Online Protection guidelines. They state how the regulator reads the law, so treat them as the expected minimum.
5. Course material. Where it differs from the Standard, **the Standard governs.**
6. Industry standards: OWASP ASVS 5.0.0 and API Security Top 10 2023, OpenAPI, IETF RFCs, NIST SSDF, SRE practice. The `S3-…` requirements that adopt them are in the standards playbook, `PLAYBOOK-3S-Web-Backend-Standards.md`.
7. The approved blueprint (D-03 to D-05).

The higher source wins. **A stricter duty in Kenyan law or regulator guidance (items 3–4) always applies as well:** where the Standard and the law cover the same point, meet both, and where they differ, meet the stricter. Record any real conflict between the Standard and an Act in D-18 and escalate it to the Head of ICT and the MCDA's legal adviser. This order matches the master playbook, Playbooks 1 and 2, and the standards playbook (`PLAYBOOK-3S-Web-Backend-Standards.md` §2) (aligned 2026-12-04).

---

## 3. Gate 0: entry criteria before any code

| # | Entry item | Evidence | Source |
|---|---|---|---|
| 0.1 | Business case, feasibility | D-01, D-02 | Std 6.3.1.21(a), p.19 |
| 0.2 | Signed requirements covering **integration points, data storage and retention, legislative, security and privacy needs, roles, logging/audit needs, reporting, expected volumes** | D-03 | Std Annex 9, p.139 (the list under "Document:") |
| 0.3 | Analysis: performance, interfaces, data definition and database requirements; access frequency; dependencies; storage growth; maintenance needs | D-03 / D-04 | Std Annex 9, p.140 |
| 0.4 | High-level design: services, database, gateway, integration patterns, hosting, DR site | D-04 | Std Annex 9, p.140; GIF pp.52–62 |
| 0.5 | Detail design: procedures and functions, control logic, database access, feeds in and out, backup and recovery, exception handling; reviewed with application and data architects; final design walkthrough | D-05 | Std Annex 9, pp.140–141; Course p.69 |
| 0.6 | **API contract v1** (OpenAPI 3.1; AsyncAPI 3.0 for events) reviewed and tagged | Contract repo; D-05 annex | GIF pp.63, 68 |
| 0.7 | **Legal basis and data-sharing agreements** for every integration with another MCDA ("No technical integration occurs without prior legal authorization, organizational agreement, and semantic approval"). Each DSA covers the ODPC's elements: parties, purpose and basis, data categories, transfer method, security measures, retention and deletion, update frequency, format and custodian | DSA/MoU references in D-05 | GIF pp.51, 57–58; [DSC 3.2–3.5, pp.7–12]; [DPGR r.21, p.14] |
| 0.8 | **Semantic approval**: data definitions use approved GEA/GIF data dictionaries, code lists and reference data | D-20 | GIF pp.41, 58–59, 67, 165 |
| 0.9 | Data classification and DPIA. Map the four classification schemes to one in D-20 (master §4.10.4 item 5). The DPIA is **mandatory** for automated decisions or profiling, biometrics, children's data, large-scale processing, dataset matching, systematic monitoring and innovative technology [DPGR r.49, p.26], and must be **submitted to the ODPC 60 days before processing starts** [GN-DPIA 9.B, p.10]. Put the submission date in the plan, counted back from go-live. | D-20; D-10 link; submission date in D-06 | GIF pp.108, 112–113; [DPA s.31, p.21] |
| 0.10 | Stack decision, including the **stored-procedure position** (§5) | D-18 | Std Annex 9, pp.141–142 |
| 0.11 | Hosting decision (private cloud / GoK data centre, Kenya residency, DR site) and a cloud risk assessment if applicable, accepted by the CISO. Under the Cloud Standard: no critical application in a public cloud; data stored and processed in Kenya; ICTA-accredited providers in Tier III+ facilities; GoK-owned encryption keys | D-04; risk register | InfoSec 7.3; GEA p.142; [CLOUD 6.2, 6.5, 6.8, 6.10, 6.11, 6.13, p.12] |
| 0.12 | Separate dev, test, UAT and prod environments; no developer access to production | Environment register | Std Annex 9, p.139; InfoSec 7.2 |
| 0.13 | Change register; module header templates (C#/Java/TypeScript/Python **and SQL**) | D-08, D-12 | Std 6.3.1.31, p.25; Annex 9, pp.142, 145 |
| 0.14 | DBA named and engaged (functions and triggers need DBA authorization) | Project org chart | Std Annex 9, p.141 |
| 0.15 | **Architecture compliance:** Architecture Brief submitted to the GEA Architecture Review Board; decision (Approved / Approved with Conditions) filed; review path (Full or Delegated) known. Any exception, such as public-cloud hosting or an ESB below maturity Level 3, needs a **dispensation**. | ARB decision filed with D-04; dispensations in D-18 | GEA pp.211–212 |
| 0.16 | **Information-security objectives and risks** in the project's objectives and risk register; security requirements specified and approved as part of the design | D-06 risk register; D-10 | InfoSec 5.4.1–5.4.2; InfoSec 7.1.1–7.1.3 |
| 0.17 | **Kenyan compliance triggers recorded** (master §4.10.2): personal data? sensitive data (health, biometrics, finance)? children? automated decisions or AI? strategic-interest data (ID, elections, public finance, protected systems, basic education, health)? e-signatures or e-payments? records of business transactions? public information to disclose? critical information infrastructure? Each "yes" brings the matching rows of §13 into D-03 as requirements. | Trigger list in D-10 | Master §4.10.2 |
| 0.18 | **Registrations and contracts.** The MCDA is registered with the ODPC as data controller, and every processor (the vendor, hosting, SaaS, SMS and e-mail providers) as data processor; written processor contracts in place. The vendor is ICTA-accredited and its ICT professionals ICTA-registered. For a vendor build: source-code and IP assignment, escrow and data-use terms agreed (§10). | Certificates and contracts in D-49 | [DPA s.18, p.15; s.42, p.28]; [DPRR Third Schedule, p.13]; [ITG 11.4.4, p.19; 14.3(f), p.22]; [ERP 6.1.2.4–6.1.2.5, pp.14–16] |

---

## 4. Reference architecture

### 4.1 Course four-tier mapping

| Course tier (Course p.9) | In this project |
|---|---|
| Client tier | Consuming systems, mobile apps, web frontends (not built here) |
| Presentation tier | API layer: controllers, request/response models, OpenAPI. A BFF, if any. |
| **Application tier** | Domain services, business rules, workflow, integration adapters, batch jobs |
| **Persistence tier** | Data access through **stored procedures**; the database; file and object storage |

Course p.8 requires **separation of presentation and business logic** (so presentation and logic can run on different servers), and **separation of business and data logic** (so the application is "independent of the database type" and avoids vendor reliance) (Course pp.8–9).

> **Reconciling the two.** Stored procedures (Annex 9) tie data logic to the DBMS, while Course p.9 asks for independence from the database type. Resolve this as follows. Keep **business rules in the application tier** and use stored procedures for **data access** (CRUD, set-based queries, data validation and auditing). Expose them through a repository interface, so the domain layer does not depend on the database type. Record the split in D-05.

### 4.2 Reference diagram

```
 Consumers: mobile apps · web frontends/BFF · other MCDA systems · partners
        │                          │
        ▼                          ▼
 External API Gateway         Internal API Gateway / Security Server (GIP)
 (public & partner zone)      (MCDA & inter-system zone; mTLS, signed messages)
   auth · rate limits · schema validation · audit · WAF
        └──────────────┬───────────┘
                       ▼
 ┌──────────────── Backend service(s) ─────────────────────────────┐
 │ API layer (OpenAPI 3.1)  →  Application/domain services          │
 │   → Integration adapters (GIP, shared platforms, legacy via ESB) │
 │   → Repository interfaces → Stored procedures (DB)               │
 │ Batch/scheduled jobs (identified batch runs)                     │
 │ Outbox → Message/event broker (if approved pattern)              │
 └───────────────┬──────────────────────────────────────────────────┘
                 ▼
  Database (primary) ── replica / DR site (Kenya) ── encrypted backups
  Object storage (documents) ── immutable audit log store ── SIEM
```

### 4.3 Architecture rules

| Rule | Source |
|---|---|
| **B1. API-first.** Every capability is exposed through a documented, versioned API before any UI is built on it. | GIF pp.40, 63; GEA p.128 |
| **B2. Reuse before build.** Consume shared platforms (national identity, eCitizen, government payment gateway, notifications, registries such as IPRS and KRA GavaConnect) instead of re-implementing them. | GEA pp.39, 127–128; GIF p.63 ("Reuse Before Build") |
| **B3. No bespoke point-to-point integrations.** Use GIF-approved patterns through the GIP. | GIF pp.54, 62 |
| **B4. Federated data.** Data stays with its authoritative source; don't copy another agency's master data without legal basis. | GIF pp.41, 51 |
| **B5. Loosely coupled, component-based services.** A modular monolith is acceptable and often preferable; split into microservices only when scaling or ownership requires it (GIF p.164 marks microservices as *recommended*, not mandatory). | Course p.8; GIF pp.40, 164 |
| **B6. Database isolated** from the web tier and fully secured. | Std 6.5.21 i(b), p.36; Course p.59 |
| **B7. Data in Kenya.** Sensitive and personal data is stored and processed within Kenya. Strategic-interest data (civil registration and ID, elections, public finance, protected systems, basic education, health) is processed on a server in a Kenyan data centre, or keeps at least one serving copy there; biometric data keeps one full, up-to-date serving copy in Kenya. Encryption keys are GoK-owned. | GEA p.142; [DPA s.50, p.34]; [DPGR r.26, p.17]; [GN-BIO 10.6, p.33]; [CLOUD 6.5, 6.8, p.12] |
| **B8. Open standards and vendor neutrality.** Portability and an exit path in open, machine-readable formats with a data dictionary. | GEA pp.39, 142; Course pp.61, 69; [CLOUD 8.7, 8.10, pp.19–20]; [ERP 6.1.2.5, pp.15–16] |
| **B9. Privacy services are part of the architecture**: a consent store, a data-subject-rights workflow with legal clocks, a retention and disposal engine, a processing record (RoPA) and an audit trail. Mobile and web clients only present them. | [DPA s.41, p.27]; [DPGR rr.27–36, pp.18–20] |
| **B10. Records captured at the source.** Business transactions that are records are captured into an ERMS or a records store with automatic metadata, unique non-editable IDs and no alteration or deletion outside an approved disposal authority. | [ERMS 7.1.1, p.12; 7.2.6–7.2.11, pp.12–13]; [ERM 7.3.4, p.13] |
| **B11. Separation of duties in the system.** Maker-checker and segregation of duties are enforced by the application for financial and approval workflows, not only by procedure. | [ERP 6.3.3, p.21]; [ITG 14.3(c), p.22] |

---

## 5. Technology decision and the Annex 9 position

Annex 9 applies most directly to the backend, so read it literally first.

| Annex 9 provision (Std pp.141–142) | Required action |
|---|---|
| "**SQL and .Net are the standard development platforms** for enterprise applications." | **Default stack: .NET (current LTS) + SQL Server or PostgreSQL.** Any other language (Java/Spring, Node/TypeScript, Python, Go) needs a **D-18 deviation**, citing Course p.69 (language free if interoperable and open-standards based) and showing in-house skills (Std 6.3.1.20, p.19; 6.3.1.36, p.26). |
| "**Stored procedures/functions are required for all Database access** (server side) … a security measure used to prevent infusion [injection] attacks." | **Default: all reads and writes through stored procedures.** The application's DB login has **EXECUTE on procedures only**, with no table rights. An ORM may map procedure results. If the team wants ORM-generated SQL instead, raise a D-18 deviation with compensating controls: parameterised queries only, no dynamic SQL, least-privilege accounts per service, row-level security for multi-party data, query review by the DBA, and SAST rules for SQL injection. |
| "New stored procedures must include all the elements in the **SQL template**." Templates exist for insert, update, delete and select, include session information, and are kept "centrally in the department share". | Create the template set in Gate 0 (§6.3) and keep it in the repo (`db/templates/`). |
| "**Functions** must be authorized and created by a DBA." "**Triggers** must be authorized and created by a DBA." | Functions and triggers go through a DBA-approved pull request. The DBA is a required reviewer for `db/functions/**` and `db/triggers/**` (CODEOWNERS). |
| "User controls must be created/maintained by a Development Team Lead(s)." | Shared reusable components (in a backend: shared libraries and middleware) are owned by Team Leads (CODEOWNERS). |
| "Application session information is required to identify who is retrieving/updating/deleting data. Procedures used to fill screen drop down lists do not require session information when the data retrieved is not sensitive." | Every procedure takes `@SessionUserId` / `@CorrelationId` (or reads them from the session context set per connection) and writes audit records (§6.4). |
| "For batch procedures special coding is used to identify a batch run." | Batch procedures take `@BatchRunId`. Each run is registered in a `batch_run` table (start, end, counts, status). |
| "Client-side coding is kept to a minimum" | Not applicable to the backend itself. The backend is where logic belongs. |

**Stack options:**

| Option | Fit |
|---|---|
| **ASP.NET Core (current LTS) + SQL Server / PostgreSQL, stored procedures through Dapper or EF Core `FromSql`** | Matches Annex 9 literally; recommended default |
| Java (Spring Boot, current LTS) / Kotlin + PostgreSQL / Oracle | Needs D-18; strong in GoK integration landscapes |
| Node.js (LTS) + TypeScript (NestJS/Fastify) | Needs D-18; shares TypeScript skills with frontends |
| Python (Django/FastAPI) | Needs D-18; good for data-heavy services |
| Go | Needs D-18; small, efficient services |

Rules for any choice: an **LTS runtime** within vendor support (Std 6.3.1.33, p.25; InfoSec 7.1.8); open-source licences recorded (D-49); container images built from minimal, patched base images.

---

## 6. Database standards

### 6.1 Schema and naming

- Naming conventions documented in D-12 and enforced by a linter (sqlfluff, or the SQL Server/PostgreSQL rule sets): for example `snake_case` tables in PostgreSQL or `PascalCase` in SQL Server, with procedure prefixes such as `usp_<Entity>_<Action>` (Std p.142, "Naming conventions must be adhered to").
- Every table has a primary key, created and updated audit columns (`created_at`, `created_by`, `updated_at`, `updated_by`), and a row version for optimistic concurrency.
- Table, column and procedure names are in **English** [ERP 6.1.2.6(f), p.17].
- Reference data and code lists come from approved **GEA/GIF code lists** where they exist (GIF p.165). Store them in tables, not code. Use ISO 3166-1 alpha-3 countries, ISO 4217 currencies, ISO 639-1 languages and ISO 8601 dates [ERP Annex 4 §4.4.2, p.46]. Each master-data domain has a named owner, steward and custodian, and is validated at entry [ERP Annex 4 §4.1.2, pp.43–44; §4.2.3, p.45].
- The data dictionary (**D-20**) records each element's definition, type, classification, retention period, source of truth and the semantic asset it maps to, plus a **"notifiable if breached"** tag for ID numbers and credentials [DPGR r.37, p.21] and whether it is personal, sensitive or strategic-interest data.

### 6.2 Migrations

- All schema changes are **versioned migration scripts** in the repo, using a tool such as Flyway, Liquibase, DbUp or EF Core migrations that **emit reviewed SQL**. No manual changes in any shared environment.
- Production migrations are **backward-compatible (expand → migrate → contract)**, so the old and new application versions can run against the same schema during deployment.
- Each migration has been tested for rollback, or has a documented roll-forward fix, and a timing estimate on production-sized data. The DBA reviews complex SQL "or when processing times need to be reviewed" (Std p.142).

### 6.3 Stored procedure template (Std Annex 9, pp.141–142, 145)

```sql
/* =============================================================================
 Module name   : usp_Application_UpdateStatus
 Purpose       : Change the status of a permit application.
 Description   : Validates the transition against ref.status_transition (BR-021),
                 updates core.application, writes audit.application_history.
                 Raises 50001 on invalid transition, 50002 on concurrency conflict.
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 PRC-031          Requirements : REQ-061, REQ-062
 Unit tests    : tSQLt class test_usp_Application_UpdateStatus (UT-210..UT-218)
 Hard-coding approval : none
 Sample execute:
   EXEC core.usp_Application_UpdateStatus
        @ApplicationId = 1042, @NewStatus = 'APPROVED', @RowVersion = 0x00000000000007D1,
        @SessionUserId = 'u-8812', @CorrelationId = 'c7b1…', @BatchRunId = NULL;

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason              | Description
 yyyy-mm-dd | <name> | CR-0045   | Rejection reasons   | Added @ReasonCode; audit includes reason
============================================================================= */
CREATE OR ALTER PROCEDURE core.usp_Application_UpdateStatus
    @ApplicationId  BIGINT,          -- target application (PK)
    @NewStatus      VARCHAR(20),     -- requested status; must be a valid transition
    @RowVersion     BINARY(8),       -- optimistic concurrency token from last read
    @SessionUserId  VARCHAR(64),     -- authenticated user (required: Annex 9 session info)
    @CorrelationId  VARCHAR(64),     -- request trace id for audit/log correlation
    @BatchRunId     BIGINT = NULL    -- set only for batch runs (Annex 9 batch identification)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    -- 1. Validate inputs (server-side validation: Std p.146)
    -- 2. Validate transition against reference table (no hard-coded statuses)
    -- 3. Update with row-version check; 0 rows => concurrency error
    -- 4. Insert audit row (who, what, when, before/after, correlation, batch)
END;
```

Write the PostgreSQL equivalent with `CREATE PROCEDURE` / `FUNCTION` and the same header. **Database unit tests** use **tSQLt** (SQL Server) or **pgTAP** (PostgreSQL) and are part of D-15.

### 6.4 Data access security

- **One database login per service.** No shared or "re-purposed" accounts (Std Annex 8, p.132). Rights: EXECUTE on that service's procedures only.
- Credentials come from the **secrets manager**, are rotated automatically, and never appear in config files or the repo (Std Annex 8, p.132; InfoSec 10.4.3).
- **Encryption at rest** (TDE or volume encryption) for all data; **column-level encryption or tokenisation** for Restricted fields such as ID numbers, health and financial data (GIF pp.113, 118–119). Encryption at rest and in transit is the ODPC's stated baseline [GN-PET p.22]; [DPA s.41(4)(c), p.27]. Pseudonymised data is still personal data: hold the re-identification key separately [GN-PET p.21].
- **Row-level security** where one database serves several organisations or regions.
- Administrative access through **privileged-access management**, with sessions logged (InfoSec 11.4; GIF p.49).
- **Audit trail:** who read or changed sensitive data, when and from which correlation ID. Write it to an append-only audit table and ship it to the immutable log store (GIF p.49; InfoSec 11.14.10–11.14.12). Nobody, including administrators, can alter the audit metadata; administrator parameter changes and unauthorised attempts are logged too, and external auditors can inspect the trail [ERMS 7.14.1–7.14.6, p.20; 7.13.16, p.19]. Audit trails and event monitoring are a regulatory control, not just good practice [DPGR r.32(g)–(j), p.19].

### 6.5 Backup, recovery and retention

- Backup and recovery requirements are defined in design (Std Annex 9, p.141). Set the **RPO and RTO** in D-03 (for example RPO ≤ 15 min, RTO ≤ 4 h for critical services).
- Automated, encrypted backups, with point-in-time recovery, held at a **second Kenyan site**. **Test restores quarterly** and record them (InfoSec 9.3.1; Std 6.3.1.30.2(b), p.24).
- **Retention** per D-03 (data retention requirements, Std p.139), the records schedule and the DPA. Implement deletion and anonymisation jobs; don't keep personal data "longer than is necessary" [DPA s.25, p.18; s.39, p.26]. Build a **retention schedule** with periodic review, and erase, anonymise or pseudonymise at its end [DPGR r.19, p.13]. Records follow KNADS-approved disposal schedules, with **legal holds** that suspend disposal; disposal is secure obliteration, including from backups [ERM 7.7.1–7.7.2, p.15]; [ERMS 7.17, pp.22–23; 7.18.10, p.25]; [ERP 6.1.2.5, pp.15–16].
- Preservation formats for long-lived records: PDF/A, relational database, ASCII or another open standard format [ERM 7.7.3, p.15].

---

## 7. API design and lifecycle

### 7.1 GIF API lifecycle (GIF pp.63–64)

| Stage | What the team does | Evidence |
|---|---|---|
| **Design** | Define the capability; align with semantic standards; model resources; write OpenAPI / AsyncAPI | D-05 annex; contract tag |
| **Build & Secure** | Implement with approved frameworks; OIDC/OAuth2; RBAC/ABAC; encryption; vulnerability scans, pen tests, conformance tests | D-10, D-15, D-26 |
| **Register & Publish** | Register in the **Government API Catalogue**; publish documentation, usage rules, SLAs; provide a **sandbox** in the developer portal. ICTA's rulebook also asks for authentication, examples, error codes and rate limits in the docs, published in Swagger UI, as a PDF manual, on the portal and in changelogs [ERP Annex 3 §3.3, pp.40–41] | Catalogue entry; D-49 (SLA); D-41 |
| **Operate & Monitor** | Latency, usage, fault rates; quotas and throttling; security logs; audits | Dashboards; D-57 |
| **Review & Optimise** | Backward-compatible enhancements; align with evolving semantics; deprecation with consumer notice | D-08 |
| **Retire** | Remove from the catalogue and gateways; archive metadata | Std 6.3.1.38–41 |

**Deployment gate (GIF pp.58–59):** "No API, message, or event may be deployed without legal and organizational authorization, semantic approval and schema registration, architecture and pattern approval, technical and security compliance". Attach these four approvals to D-36.

### 7.2 Design rules

| Topic | Rule | Source |
|---|---|---|
| Style | REST over HTTPS, resource-oriented, plural nouns, lower-case kebab-case paths, standard HTTP methods and status codes | Std Annex 8, p.132 (REST preferred); GIF p.164; [ERP Annex 3 §3.1.1, p.37] |
| Envelope | Request and response `metadata` carries `requestId`, `timestamp` and `sourceSystem` (or `status`); echo the caller's request ID | [ERP Annex 3 §3.1.3, p.38] |
| Authentication | OAuth 2.0: authorization code (with PKCE) for web and mobile, client credentials for server-to-server; **access tokens (JWT) expire within 1 hour**, with refresh tokens; RBAC scopes with least privilege and **ownership checks on every resource**; authorisation decisions logged | [ERP Annex 3 §3.2.1–3.2.2, pp.38–39]; master §4.10.4 item 2 |
| Format | **JSON** (UTF-8), ISO 8601 date-times with offsets, amounts as strings or integer minor units with an ISO 4217 currency code (KES); **XML** only where consumers need it | Course p.13; GIF pp.163–164 |
| Description | **OpenAPI 3.1** for every endpoint, with examples; AsyncAPI 3.0 for events. ICTA's ERP example uses 3.0.3: generate a 3.0.3 copy if a consumer needs one (master §4.10.4 item 3) | GIF pp.63, 68; [ERP Annex 3 §3.3, pp.40–41] |
| Errors | **RFC 9457 Problem Details**, with a stable `type` URI per error; no stack traces or technology details. Carry the ICTA envelope fields as extension members: `code` (VALIDATION_ERROR, AUTH_REQUIRED, ACCESS_DENIED, RESOURCE_NOT_FOUND, RATE_LIMITED, SERVER_ERROR, MAINTENANCE), `details[{field, issue, value}]`, `requestId`, `timestamp`. Where the national gateway expects the ERP envelope itself, return it; record the choice in D-18 (master §4.10.4 item 1) | InfoSec 10.4.6; [ERP Annex 3 §3.5, p.42] |
| Validation | Every request validated against the schema at the gateway **and** in the service; request size limits and content-type checks | InfoSec 10.4.1, 10.4.5; GIF pp.53, 59; [ERP Annex 3 §3.2.3, p.39] |
| Pagination | Cursor-based; maximum page size enforced | API4:2023 (resource consumption) |
| Idempotency | `Idempotency-Key` on POSTs that create or charge; stored responses replayed for duplicates | GIF p.117 |
| Concurrency | `ETag` / `If-Match` for updates | Lost-update prevention |
| Rate limits | Per client and per user; `429` with `Retry-After`; `X-RateLimit-Limit`, `-Remaining` and `-Reset` headers. Defaults: **1,000 requests/min per API key, 100/min per user, 20% burst** (the burst may be enforced at the API gateway; the service enforces the per-minute limits and a pre-authentication limit per IP) | GIF p.50; Std Annex 8 (efficiency); [ERP Annex 3 §3.2.4, p.39] |
| Versioning | Major version in the path (`/api/v1/`); **only backward-compatible changes within a major version**; SemVer for the contract | GIF pp.38, 64; [ERP Annex 3 §3.1.2, p.37] |
| Deprecation | `Deprecation` (RFC 9745) and `Sunset` (RFC 8594) headers; **6 months' notice and 12 months' support** for a deprecated version, with a migration guide, unless a GIF catalogue SLA says otherwise; run the old version in parallel for that period | GIF p.64; [ERP Annex 3 §3.1.2, p.37]; [CLOUD 8.5.3–8.5.4, p.19]; master §4.10.4 item 4 |
| Secrets | Never in URLs; tokens in `Authorization` headers only | InfoSec 10.4.4 |
| Non-repudiation (where required) | Signed requests or responses (JWS) and timestamps; message authentication codes | InfoSec 10.4.9–10.4.10; GIF pp.53, 116 |
| Health | `/health/live` and `/health/ready` (not public) | Operations |

---

## 8. Integration (Annex 8 and GIF)

### 8.1 Annex 8 objectives, all mandatory (Std pp.131–132)

| Objective | Implementation |
|---|---|
| Security of data in transit and at rest | TLS 1.3 / mTLS; encryption at rest (§12) |
| Simplicity of use | Clear contracts, a sandbox, examples |
| Ruggedness ("difficult to misuse, failsafe when errors are encountered") | Schema validation, idempotency, safe defaults, circuit breakers |
| Reliability | Retries with back-off, dead-letter queues, reconciliation jobs |
| Efficiency (real-time or batch as fit) | Pattern chosen by volume and latency (§8.3) |
| Minimum development cost | Reuse platforms and generated clients |
| Conform to standards | GIF catalogue |
| Trusted endpoints; data integrity maintained | mTLS, certificate pinning between servers, signed payloads where required |
| Defined user needs, roles and permissions, with **"no back-door access by users"** | RBAC/ABAC; no hidden admin endpoints; all admin access audited |
| **Non-repudiation, and on failure: "Retry the request x number of times · Display an error message to the user if possible · Send and/or log an error message to support team"** | Retry policy per integration (count, back-off, timeout) in D-05; alerting to the support queue; error surfaced to the calling client |
| Standard naming conventions | D-12 |
| Consider the volume of information to choose the method | §8.3 |

### 8.2 API keys and credentials (Std Annex 8, p.132; Course p.62; InfoSec 10.4.3)

- **One key per application**, or one per group of applications with a similar purpose. **Name keys by use case.** Keys are **read-only** where the consumer should not update data.
- Keep a secured **key register** (owner, purpose, scopes, created, expiry, rotation date). Annex 8 calls this a required "Document with appropriate key information, that is secured".
- Prefer **OAuth 2.0 client credentials with mTLS or private-key JWT** to static API keys for system-to-system calls (GIF pp.116–117: API keys for system-to-system *with* OAuth 2.1/OIDC and PKI).
- Store all passwords, keys and tokens in the secrets manager or HSM, and rotate them automatically (GIF p.118). API keys live in a KMS and are **rotated at least quarterly** [ERP Annex 3 §3.2.1, p.38].

### 8.3 Choosing the integration pattern (GIF pp.59–62)

| Need | Pattern | Constraint |
|---|---|---|
| Request/response, a consumer needs an answer now | **REST API** through the gateway | Default |
| High-assurance inter-agency exchange (signed, logged) | **Trusted exchange / security server** (X-Road style) | Where the law or the data classification requires it (GIF pp.53, 116) |
| Guaranteed delivery, load levelling, decoupling | **Message queue** (AMQP, RabbitMQ) with dead-letter queues | Idempotent consumers |
| Real-time notifications to many subscribers | **Event streaming** (Kafka, Redpanda) with a schema registry | **ESB and EDA only for MCDAs at GIF maturity Level 3 (Managed) or above** (GIF p.62) |
| Legacy protocol mediation | **ESB** | Same maturity constraint; no business logic in the integration layer (GIF p.54) |
| Bulk, scheduled | **SFTP file exchange** (CSV/XML/JSON) with checksums and manifests | Annex 8 ETL loads use designated shares, with DBAs consulted (Std p.133). Never plain FTP. |

Annex 8 lists REST (preferred), SOAP, cURL, vendor open APIs, XML-RPC, JSON-RPC, ETL file loads and scheduled tasks (Std pp.132–133). Choose by **performance (timeliness), real-time vs scheduled, and volume** (Std p.132; Course p.62).

**Integration logging (Std Annex 8, p.132):** "log successes and errors and key information (i.e. volumes of data, timestamp, recipients, etc.)", with alerts and monitoring built in.

**Integration contract and data sharing.** Every integration has documented interfaces and schemas, standard authentication, metadata on every exchange, certification before go-live and monitoring [ERP 6.6.2, p.25]. Before building a feed of personal data, test whether anonymised or aggregate data would do, and share only the minimum [DSC 3.6, p.12; 4, p.14]. When this system **receives** shared data, it may not match it against other records to identify people, and must **return or destroy** it at the end, with written confirmation [DSC 3.4, p.8]. Sub-processors only with the controller's authorisation [DSC 3.8, p.13].

**Course p.61** frames integration in four dimensions: technology, architecture, **semantic integration** (same concepts mean the same thing) and user integration. Semantic approval (Gate 0.8) is the GIF's mandatory prerequisite (GIF pp.41, 51).

---

## 9. Environments, hosting and infrastructure

### 9.1 Environments (Std Annex 9, p.139; InfoSec 7.2)

| Env | Purpose | Data | Access |
|---|---|---|---|
| dev | Developer integration | Synthetic | Developers |
| test / SIT | System and integrated testing | Synthetic | Testers |
| uat | User and consumer acceptance; partner sandbox | Masked (InfoSec 11.10) | Business users, consuming-system teams |
| perf | Load and resilience testing, production-like size | Synthetic at volume | Performance team |
| prod | Live | Live | **Operations only. No developer access** |
| dr | Disaster-recovery site | Replica of prod | Operations |

Infrastructure is **identical in shape** across environments (same IaC, different sizes), so test results carry over.

### 9.2 Hosting rules

| Rule | Source |
|---|---|
| **Private cloud deployment model, no multi-tenancy**, or a risk-assessed exception approved by the Head of ICT | InfoSec 7.3.9, 7.3.2 |
| **Kenyan data residency** for sensitive and personal data | GEA p.142; [DPGR r.26, p.17]; [DPA ss.48–50, pp.32–34] |
| **No critical application in a public cloud**; MCDA data stored and processed in Kenya; **ICTA-accredited** cloud providers only; **GoK owns and manages the encryption keys**; IAM safeguards | [CLOUD 6.2, 6.5, 6.8, 6.12, 6.13, p.12] |
| **Tier III or higher** primary and secondary data centres (or cloud equivalent); infrastructure SLA of at least **99.99%** availability with failover | GIF pp.47, 49; [CLOUD 6.11, p.12]; [DC 15.0.3, p.17; 7.1.16, p.12]; [NET 8.7(v), p.22] |
| Cloud contracts include confidentiality, conformity to law, **right to audit**, independent security certification reports, a privacy policy, data sovereignty, an **exit strategy**; also data location in Kenya, GoK ownership of data, sanitisation on exit, breach disclosure to the ODPC, retention per the Public Records Act and DPA, and SLA metrics including data classification | InfoSec 7.3.4–7.3.10; [CLOUD 6.15, p.13; 8.6, p.19; 8.12, p.21] |
| On every cloud console: retain and regularly review the provider's audit trails (logins, personal-data changes), least-privilege configuration, encryption in transit and at rest, MFA on every account possible | [GN-XB pp.26–27]; [CLOUD 8.1, p.18] |
| Network: sensitive information encrypted on the network, segmentation, default IDs changed, configuration management, patching; management over SNMPv3, a management VLAN and VPN | [NET 8.7(iv), p.22; 8.9, pp.22–23] |
| Hardened VMs or **Kubernetes/OpenShift**; **signed images from a private registry**; **IaC** (Terraform, Ansible, Helm) | GIF p.47 |
| Network segmentation and zero-trust access; reverse proxies and controlled ingress and egress; load balancing | GIF p.48 |
| Prefer shared government infrastructure (GoK private cloud, shared data centres) before buying agency-specific hardware | GEA p.142 ("Shared Infrastructure First") |
| **Policy-as-code** checks on IaC and the cluster (OPA/Gatekeeper, Conftest) | GIF pp.49, 116, 118 |

### 9.3 Configuration and secrets

- Configuration through environment variables or a config service (twelve-factor). **No environment-specific values in code.** Unavoidable constants go in the D-14 register (Std p.142).
- Secrets come only from the secrets manager (for example HashiCorp Vault or the cloud KMS) or the HSM, with **activation and expiry dates** and a rotation procedure (InfoSec 12.2.1–12.2.2).

---

## 10. Repository, branching, versioning and module headers

- Repos are owned by the MCDA; access is on business need and audited (InfoSec 11.2). The program source is **not held on operational systems** (InfoSec 11.2.1). There is an escrow or source-handover clause if a vendor builds the system (InfoSec 7.1.12). ICTA's ERP Standard sets the terms to use: source code and IP **assigned to the GoK in present tense** (or perpetual, irrevocable rights); escrow of buildable source, dependencies, build scripts and documentation, verified and **updated every major release and at least twice a year**; the vendor may not withhold source needed to fix a critical vulnerability; an open-source inventory with licences [ERP 6.1.2.4, pp.14–15]. The vendor may not use system data for any secondary purpose, including AI training; on exit it hands over the data in open, machine-readable formats with a data dictionary and schema, gives 90 days' assistance, and certifies deletion including backups [ERP 6.1.2.5, pp.15–16].
- Trunk-based development; Conventional Commits carrying change IDs (`fix(api): reject expired permits [CR-0052]`); SemVer for services and for the API contract; a CHANGELOG (Std 6.3.1.31(g), p.25).
- **CODEOWNERS:** the DBA for `db/functions/**` and `db/triggers/**`; Team Leads for shared libraries; the Security lead for `auth/**` and the gateway config (Std p.141).

**Module header, C# example (Std p.142; D-12):**

```csharp
/*
 * Module name   : PermitApprovalService
 * Purpose       : Apply approval rules to permit applications.
 * Description   : Checks officer's jurisdiction (BR-012) and transition rules (BR-021),
 *                 calls core.usp_Application_UpdateStatus, publishes PermitApproved event
 *                 via transactional outbox. All decisions audited with correlation id.
 * Original author : <name or account>
 * Original implementation date : yyyy-mm-dd
 * Design ref    : D-05 SVC-07, PRC-031   Requirements : REQ-061..REQ-064
 * Unit tests    : PermitApprovalServiceTests (UT-301..UT-322)
 * Hard-coding approval : none
 * Sample execute: await service.DecideAsync(new Decision(1042, Approve: true), user, ct);
 *
 * CHANGE CONTROL LIST
 * Date       | Author | Change ID | Reason | Description
 * yyyy-mm-dd | <name> | CR-0045   | <why>  | <what changed>
 */
```

Module size: Annex 9's "4 page rule of thumb" (Std p.147). Treat about 250 lines per class and about 40 per method as the trigger to split, and enforce it with analysers. The checklist also asks you to weigh "size and quantity of data that would need to be passed between routines", temporary tables, and extra database reads and writes before splitting (Std p.147).

---

## 11. Coding standards

| Annex 9 goal (Std p.141; Course p.69) | Backend meaning | Check |
|---|---|---|
| **Maintainability** ("Can I find … understand … change … with low risk … detect and diagnose quickly?") | Clean layering (API → application → domain → data); dependency injection; small modules; meaningful names; structured logs | Analysers, architecture tests, review |
| **Dependability** ("correct output for each possible input") | Validation at every boundary; explicit error handling; transactional integrity; idempotency | Unit and property-based tests; DB tests |
| **Efficiency** | Set-based SQL; indexes reviewed by the DBA; async I/O; caching with explicit invalidation; no N+1 queries | Query plans, load tests |
| **Usability** | Consistent, documented APIs, with a developer experience fit for consumers | Contract review; sandbox feedback |

**Backend rules:**

1. **Every input from an untrusted source is checked**, including from other government systems (Std p.146). Validate types, ranges, lengths, formats and business rules.
2. **All validation is on the server** (Std pp.146–147). Validation in stored procedures is the data-integrity backstop (Std p.147, "Stored procedures used as the method for data validation/delivery").
3. **Exception handling is defined in design** (Std p.141) and implemented consistently: domain errors map to 4xx Problem Details; unexpected errors map to 500 with a correlation ID, are logged with context, and expose no internal details.
4. **Error messages are a managed set**: an error catalogue with codes, used by all services (Std p.146).
5. **No hard-coding** of credentials, URLs, thresholds, fees or status lists. Use configuration or reference tables. Exceptions go to D-14 with BSA approval (Std p.142).
6. **No dynamic SQL built from input.** Use stored procedures or parameterised queries only (Std p.141 rationale; OWASP).
7. **Time:** store UTC; synchronise clocks with NTP; display in Africa/Nairobi time at the edges (InfoSec 11.14.13).
8. **Concurrency:** optimistic locking on updates; idempotent handlers for retries and messages.
9. **Walkthrough** before promotion, with the BSA and a Team Lead, **plus the DBA for complex SQL or performance-sensitive changes** (Std p.142; D-16).
10. **Documentation** (OpenAPI descriptions, runbooks, ADRs) updated in the same pull request (Std p.142; D-19).
11. **Secure coding** in the language's idiom (OWASP cheat sheets, the framework's security guidance), checked by review and static analysis on every change. Every developer must be able to prevent, find and fix the common vulnerabilities (InfoSec 7.1.4, 7.1.6, 7.1.9–7.1.11). ICTA's competence framework lists application security among developer certification areas [HC 9.1.4.2.2(vi), p.22].
12. **English in the code.** All source code, identifiers, comments, database field names and log or system messages are in English. Only user-facing messages are localised [ERP 6.1.2.6(f), p.17].
13. **Engineering baseline the MCDA can maintain.** Current, vendor-supported tools; code, configuration and documentation in version control; automated build and deployment; automated unit, integration and performance tests; MCDA staff with access to dev and test; no black-box components [ERP 6.1.2.6, pp.16–17]. Naming and SDLC standards follow the organisation's [HC Annex A.4, pp.35–37]; the methodology is documented in D-06 [ITG 9.5(h), p.16].
14. **Configuration over customisation** when the backend is built on a product (ERP, CRM, case management): any customisation needs a Customisation Impact Statement approved by the ICT Steering Committee, and changes go through configuration management with a CMDB [ERP 6.1.2.1, p.13; 6.1.3, p.18].
15. **Segregation of duties and maker-checker** coded into approval and financial workflows: the same user cannot create and approve the same transaction [ERP 6.3.3, p.21].

---

## 12. Security

Std 6.3.1.27 (p.23) requires software assurance and conformance with the Information Security Standard. Use **OWASP ASVS 5.0.0** for requirements, the **OWASP API Security Top 10 (2023)** as the API risk checklist, and the **OWASP Top 10:2025** for awareness. Record verification in **D-10**.

### Threat model (before the controls)

A backend can be delivered on its own (§1), so it carries its own threat model; in a full-stack project it is the core of the system model (Playbook 4 §14).

| Step | What to do | Evidence |
|---|---|---|
| **Scope** | Draw the data-flow diagram from D-04/D-05: every API and consumer, the gateway, services, database, message broker, batch jobs, integrations with other MCDAs and shared platforms, admin paths, backups and the DR site. Mark trust boundaries and where Restricted and personal data flows. | DFD in D-10 |
| **Identify** | Apply STRIDE (or similar) to each element and flow. Use the OWASP API Security Top 10 (§12.2) and the InfoSec 10.4 checklist (§12.3) as prompts. Include insider and privileged-admin threats, partner-system compromise, stolen API keys, injection through stored procedures and integrations, ransomware against the database and backups, and denial of service. | Threat list |
| **Rate and treat** | Rate likelihood and impact; decide to mitigate, transfer or accept; trace each mitigation to an ASVS requirement, a control in this section and a test in D-24. Accepted risks go to the risk register with an owner. | D-10; D-06 risk register |
| **Link to privacy** | Threats to personal data feed the DPIA, and threats whose impact is a notifiable breach (D-20 tags) are rated high by default [DPGR r.37, p.21]. | DPIA; D-10 |
| **Keep current** | Review at every phase gate, on every new integration or data category, after every serious incident, and before the pen test, whose scope it sets. | D-10 revision history |

The model is the risk assessment required for systems holding personal data [DPGR r.32(b), p.19] and the basis for the security requirements specified in design (InfoSec 5.4.2, 7.1.1–7.1.3). For a critical information infrastructure system it also supports the CII risk and compliance duties [CMCA ss.9–13, pp.14–16].

### 12.1 Assurance level by classification (GIF pp.112–113)

| Classification | ASVS | Mandatory extras |
|---|---|---|
| Public | L1 | Integrity controls |
| Internal | L2 | Authentication; basic encryption; API gateway mediation |
| Confidential | **L2** | 2FA for users; encryption in transit and at rest; audit logging; access control |
| Restricted | **L3** for critical functions | Zero-trust; ABAC; **HSM-backed key management**; privileged-access monitoring |

### 12.2 API Security Top 10 (2023) controls

| Risk | Control |
|---|---|
| **API1 Broken Object Level Authorization** | Every data access checks that the caller may access *that* object (owner, jurisdiction, role). Enforce it in the service **and** in procedure parameters (`@SessionUserId`). Test it with role-switching tests (Std p.147). |
| **API2 Broken Authentication** | OIDC/OAuth 2.0 through the national or MCDA IdP; short-lived JWTs validated for signature, `iss`, `aud`, `exp` and `nbf`; mTLS or private-key JWT between services; MFA for Confidential data and above (InfoSec 11.5; GIF pp.48, 113) |
| **API3 Broken Object Property Level Authorization** | Explicit response DTOs (no entity serialisation); allow-lists for writable fields (prevents mass assignment) |
| **API4 Unrestricted Resource Consumption** | Rate limits, quotas, maximum page sizes, payload size limits, timeouts, upload limits (GIF p.50) |
| **API5 Broken Function Level Authorization** | Deny by default; admin functions on separate routes with separate scopes; RBAC/ABAC policy reviewed |
| **API6 Unrestricted Access to Sensitive Business Flows** | Anti-automation on high-value flows (registration, payments, OTP): velocity checks, step-up authentication |
| **API7 Server-Side Request Forgery** | No user-supplied URLs fetched, or allow-lists with egress controls |
| **API8 Security Misconfiguration** | Hardened images; security headers; CORS allow-lists; error-detail suppression; config scanned by policy-as-code |
| **API9 Improper Inventory Management** | Every API and version registered in the Government API Catalogue; old versions retired; no undocumented "shadow" endpoints (GIF pp.63, 66–67) |
| **API10 Unsafe Consumption of APIs** | Validate and sanitise responses from third-party and other government APIs; timeouts and circuit breakers; TLS verification on |

### 12.3 InfoSec 10.4 checklist for APIs (InfoSec 10.4.1–10.4.10)

- [ ] Agreed message-format standards are validated (10.4.1)
- [ ] Encryption standards are agreed with each party (10.4.2)
- [ ] Service-account credentials are encrypted or hashed (10.4.3)
- [ ] No credentials, session tokens or API keys in URLs (10.4.4)
- [ ] All request parameters are validated against injection (10.4.5)
- [ ] Error messages do not reveal backend technologies (10.4.6)
- [ ] Authentication and authorisation confirm messages come from authorised parties (10.4.7)
- [ ] Tampering with active transactions is detected, alerted and recorded (10.4.8)
- [ ] Electronic signatures are used where non-repudiation is required (10.4.9)
- [ ] Message authentication codes protect integrity in transit (10.4.10)

### 12.4 Cryptography and keys

- TLS 1.3 everywhere (1.2 minimum, with approved cipher suites); mTLS between services and for inter-agency calls (GIF pp.40, 110, 116).
- AES-256 at rest (GIF p.118); FIPS 140-2/3 validated modules and **HSMs** for key custody at Restricted level (GIF p.116).
- A key-management policy covering generation, activation and expiry, rotation, revocation, logging of cryptographic operations and segregation of duties (InfoSec 12.2; GIF p.118). The ODPC adds CSPRNG generation, HSM-grade storage and documented recovery [GN-PET p.23]; keys for cloud-hosted MCDA data are **owned and managed by the GoK** [CLOUD 6.8, p.12].
- Certificates from the **National PKI** or an approved CA; automated renewal and expiry monitoring. Electronic signatures that must satisfy a law come from a **CA-licensed** certification-service provider [KICA ss.83D–83E, p.57].

### 12.5 Verification

- SAST, SCA, secret scanning, container and IaC scanning in CI (GIF p.119).
- **DAST and API fuzzing** against the OpenAPI description (for example ZAP API scan, Schemathesis).
- An independent **penetration test** before go-live, and after major changes (InfoSec 7.1.5; GIF pp.64, 69, 114–115).
- **Written authorisation first.** Every scan, fuzzing run and pentest needs the system owner's written authorisation with scope and dates, kept on file; unauthorised testing can be an offence [CMCA s.18(3)(a), p.20]. Regular vulnerability testing is itself a legal duty [DPGR r.32(k), p.19].
- Vulnerability disclosure policy and `security.txt` (Std 10.3.10, p.47).
- **Vulnerability management** with defined patch timelines, for example critical ≤ 7 days and high ≤ 30 days (InfoSec 9.4.1–9.4.9).
- **Annual security audit** (Std 6.3.1.35, p.26; D-57). Re-run security testing after any major change (GIF p.115, step 10).

### 12.6 Privileged and administrative access

- **Accounts:** unique IDs; privileged rights granted per role, time-limited where possible, and separate from day-to-day accounts; regular access reviews; need-to-know access [DPGR r.32(d), p.19]; MFA on as many accounts as possible [GN-XB p.26]. Leavers' access is revoked **immediately**, which is a legal duty, so automate deprovisioning (InfoSec 11.3–11.7; [CMCA s.41, p.30]). Restricted-level systems monitor privileged access (GIF pp.112–113).
- **Admin consoles and back-office sign-in:** reveal the minimum before sign-in; a generic error that doesn't say which field was wrong; brute-force protection; every attempt logged and suspected attacks raised as security events; inactive sessions ended (InfoSec 11.11.1–11.11.16).
- **Privileged utilities** (database admin tools, `kubectl`, cloud consoles, migration runners): limited to a few named, authorised people, kept separate from application software, available only for the duration of an authorised change, and every use logged (InfoSec 11.12.1–11.12.6).
- **Uploaded files** from users or partners are scanned for malware before processing (InfoSec 10.3.2).

---

## 13. Privacy, data protection and records

The backend is where Kenyan privacy and records law is **enforced and evidenced**: clients present the features, but the consent store, rights workflow, retention engine, audit trail and breach data live here. This section applies to the backend the duties that master playbook §4.10.3 lists in full. Every row becomes a requirement in D-03 (with an ID) and a test in D-24 whenever its trigger (Gate 0 item 0.17) applies.

### 13.1 Registration, assessment and accountability

| Obligation | Backend implementation | Source |
|---|---|---|
| **ODPC registration** of the controller and every processor; sectors such as education, health, financial services, telecoms and transport register regardless of size | Confirmed at Gate 0 (0.18); certificates in D-49; changes of particulars reported within 14 days | [DPA s.18, p.15]; [DPRR r.4; r.13, p.5; Third Schedule, p.13]; [GN-REG p.20] |
| **DPIA** | Data flows, retention, sharing, risks and mitigations; updated on change. Mandatory for the r.49 triggers; **submitted to the ODPC 60 days before processing starts** | [DPA s.31, p.21]; [DPGR rr.49–50, p.26]; [GN-DPIA 9.A–9.B, pp.8–10]; [GN-PS p.23]; GIF p.108 |
| **Processor contracts** | Written contracts with every processor (hosting, SaaS, SMS, e-mail, AI services); no sub-processor without authorisation; a processor tells the MCDA of a breach within 48 hours | [DPA s.42, p.28; s.43, p.29]; [DPGR rr.24–25, p.16]; [DSC 3.8, p.13] |
| **DPO contact** | Expose the Data Protection Officer's contact through the privacy-notice API, the developer portal and every rights and complaints response, so every client shows the same details | [GN-DPO p.20]; [DPA s.24, p.17] |
| **Data protection policy and RoPA** | Keep the record of processing (data map) generated or checked from D-20 and the integration register, so it stays current | [DPGR r.23, p.15]; [GN-POL p.20] |
| **Principles**: lawful, minimal, accurate, limited retention, secure | Collect only the fields in D-20; retention jobs; data-quality checks | [DPA s.25, p.18]; InfoSec 14.4.1 (data policy for PII) |
| **By design and default** | Pseudonymise analytics; tokenise identifiers; role-limited views; risk assessment, robustness, need-to-know access, secured transfers and storage, backups, audit trails, breach routines and regular vulnerability testing (the r.32 list, items (a)–(k)) | [DPA s.41, p.27]; [DPGR rr.27–36, pp.18–20]; GIF pp.114, 118–119 |

### 13.2 Lawful basis, consent and notice

| Obligation | Backend implementation | Source |
|---|---|---|
| **Lawful basis per purpose** | Record the basis for each processing purpose in D-20 (for most MCDA services, a legal obligation or public task, not consent). Never switch basis retrospectively | [DPA s.30, p.20]; [GN-PS p.13]; [GN-CON p.10] |
| **Consent store** (where consent is the basis) | Per user and purpose: granted or withdrawn, timestamp, notice version, channel, and what was shown. The controller bears the burden of proof, so this record is the evidence. Withdrawal stops the processing for that purpose; a changed purpose needs new consent | [DPA s.32, p.22]; [DPGR r.4, p.4]; [GN-CON pp.8–9] |
| **Privacy notice** | Serve the current notice and its version to clients through an API; keep a machine-readable version | [DPA s.29, p.20]; [DPGR r.30, p.18] |
| **Data collected indirectly** (for example from another agency or registry) | Inform the data subject within 14 days, unless an exemption applies | [DPGR r.6, p.6] |

### 13.3 Data-subject rights workflow

| Right | Backend implementation | Deadline | Source |
|---|---|---|---|
| Access | Assemble the subject's data across services; deliver securely | **7 days** | [DPA s.26, pp.18–19]; [DPGR r.9, p.8] |
| Rectification | Correct and propagate to recipients | 14 days | [DPA s.40, p.27]; [DPGR r.10, p.9] |
| Erasure | Delete or anonymise unless a retention duty applies; a refusal notice within 7 days | 14 days | [DPA s.40, p.27]; [DPGR r.12, p.9] |
| Restriction | Flag records so they are stored but not processed | 14 days | [DPA s.34, p.23]; [DPGR r.7, p.6] |
| Portability | Export in a **structured, commonly used, machine-readable** format (JSON or CSV with a schema) | 30 days | [DPA s.38, p.26]; [DPGR r.11, p.9] |
| Objection and marketing opt-out | Stop the processing; a marketing opt-out takes effect within 7 days. Automated marketing by SMS, push or e-mail is sent **only to opted-in users**; every message carries a free, simple opt-out; one suppression list is checked before each send, by every channel and every bulk-messaging provider | 7 days for marketing | [DPA ss.36–37, p.25]; [DPGR r.16, p.12; r.18, p.13]; [KICA-CP r.17, pp.8–9] |
| Anonymous or pseudonymous dealing | Support it where the service allows | — | [DPGR r.20, p.14] |

Build a **request register** (reference, subject, right, received, due date, status, outcome, evidence) with clocks and escalation alerts. Requests for children are made by a parent or guardian [DPA s.27, p.19]. The register, consent records and logs must be retrievable quickly, because the respondent to an ODPC complaint has **21 days** to answer [DPCR r.11, p.6]. Complaints the service receives get an acknowledgement, a reference number, a timeline and an escalation route, and the channel is accessible to persons with disabilities [KICA-CP r.7, pp.4–5; r.8, p.5].

### 13.4 Automated decisions, AI and biometrics

| Obligation | Backend implementation | Source |
|---|---|---|
| **Automated decisions** with legal or similarly significant effects | Do not decide solely by automated means unless an exception applies; record the logic used; give a human-review route and an error-prevention step; DPIA mandatory | [DPA s.35, p.24]; [DPGR r.22, p.15; r.49(1)(a), p.26] |
| **AI services** (models hosted or called by the backend) | Bias testing and model documentation; explainability review and DPO sign-off before deployment; drift and discrimination monitoring; an **AI incident register**; disposal at decommissioning. For generative AI, **personal-data leakage tests** before launch and after each retraining, and a route to correct or delete personal data in outputs. Keep the AI system in the AI inventory | [GN-AI Stages 3–7, pp.40–43; p.52; p.53] |
| **Agentic AI** | Enforced action scope; human approval before high-impact or irreversible actions; pause, interrupt and rollback; tamper-evident action log; prompt-injection risk assessment; a named accountable person | [GN-AI p.54] |
| **Vendor and SaaS AI** | Contracts forbid using MCDA data to train the provider's models | [ERP 6.1.2.5, p.15] |
| **Biometric data** | Sensitive data: DPIA mandatory; encryption, access control and audits; one full serving copy in a Kenyan data centre; accuracy tested across skin tone, gender, age and disability; a non-biometric alternative path | [DPGR r.49(1)(c), p.26]; [GN-BIO 10.3, p.30; 10.6–10.7, p.33]; [GN-ET p.21] |
| **Children's data** | Age and parental-consent records; highest-privacy defaults for child accounts; auto-delete at end of retention; DPIA mandatory | [DPA s.33, p.23]; [GN-CHD 9.2–9.5, p.20; 14, p.30]; [COP 8.2.9, p.8] |

### 13.5 Localisation, transfers and sharing

| Obligation | Backend implementation | Source |
|---|---|---|
| **Localisation** | Data processed and stored in Kenya (B7); strategic-interest data on a Kenyan server or with a serving copy in Kenya | [DPA s.50, p.34]; [DPGR r.26, p.17]; [GN-PS p.26]; GEA p.142 |
| **Cross-border transfer** | Only with safeguards, adequacy, necessity or consent; documented before, during and after; covers SaaS, AI APIs and support access from abroad | [DPA ss.48–49, p.32]; [DPGR rr.39–48, pp.22–25]; [GN-XB pp.15–25] |
| **Legal basis for inter-agency sharing** | A Data Sharing Agreement before the integration goes live; the **DSA validation gate**; minimum data; no matching by the receiver; return or destroy at the end | GIF pp.51, 57; [DSC 3.2–3.6, pp.7–12]; [DPGR r.21, p.14] |
| **Masked data outside production** | Test, UAT and partner sandboxes use masked, pseudonymised or synthetic data | InfoSec 11.10; [GN-AI p.41]; [GN-PET p.21] |

### 13.6 Records, e-transactions and access to information

| Obligation | Backend implementation | Source |
|---|---|---|
| **Capture records** from business transactions | Integrate with an ERMS or records store; capture metadata automatically; unique, non-editable IDs; automatic date-time | [ERMS 7.1.1, p.12; 7.2.6–7.2.11, pp.12–13; 7.8, p.15]; [ERM 7.3.3–7.3.4, p.13] |
| **No alteration or deletion** | Records complete and unaltered; no deletion, even by administrators, outside an approved disposal authority; legal holds | [ERMS 7.1.3–7.1.4, p.12; 7.12.1, p.18; 7.17, pp.22–23]; [ERM 7.2.7, p.13] |
| **Legally valid e-records** | Keep records accessible for later reference, in the original or a demonstrably accurate format; **retain the origin, destination and date-time of dispatch and receipt**; assure integrity from creation | [KICA ss.83G–83I, pp.58–59]; [ATI-R r.23(2), p.13] |
| **Receipts for submissions** | Authenticate the sender, check integrity, timestamp receipt and return an acknowledgement with a unique reference | [ERM 7.2.3–7.2.6, pp.12–13]; [KICA s.83M, pp.59–60] |
| **E-signatures** | Where a law requires a signature: an **advanced electronic signature** (signature-creation device, uniquely linked to and controlled by the signatory, changes detectable) from a CA-licensed provider; attribution rules for automated systems | [KICA s.83O, p.60; ss.83D–83E, p.57; s.83L, p.59] |
| **Classification of records** | Map record classification to the master scheme; warn when classification is lowered; log unauthorised access attempts | [ERM 7.5.3, p.13]; [ERMS 7.13.12–7.13.16, p.19]; master §4.10.4 item 5 |
| **Search and redaction** | Search never reveals records the user may not see; produce redacted extracts | [ERMS 7.20.13, p.27; 7.23, p.28] |
| **Backup and recovery of records** | Backup with rollback; report errors saving data; tell users when a recovery is incomplete | [ERMS 7.26, p.29; 7.29, p.30] |
| **Access to information** | Public entities computerise their records; tampering with a record to defeat a request is an offence. If the system handles ATI requests: the register fields, the 21-day decision clock (48 hours for life or liberty), access within 2 working days of payment, machine-readable and accessible disclosure | [ATI s.9, p.11; s.11, p.12; s.17(3)(c), pp.14–15; s.18, p.15]; [ATI-R r.9, p.6; r.12, p.8; r.22, pp.12–13] |
| **Generated documents** (certificates, receipts, reports) | Tagged, accessible PDFs | [KS2952 11, pp.48–60] |

### 13.7 Breach detection and notification data

| Obligation | Backend implementation | Source |
|---|---|---|
| **Personal-data breach** | Detection (SIEM), an incident runbook and a DPO escalation path; notify the ODPC **within 72 hours**; tell data subjects in writing | [DPA s.43, p.29]; InfoSec 11.14 |
| **Cyber-attack report** | Report attacks, intrusions and disruptions to the NC4 Committee **within 24 hours**: how it happened, number affected, risk of harm, reasons for any delay. One incident may need both reports (master §4.10.4 item 7) | [CMCA s.40, p.30] |
| **Notifiability** | Use the D-20 tags (ID number plus listed data, or credentials) so the incident tool can work out whether a breach is notifiable | [DPGR r.37, p.21] |
| **Incident record** | Date and circumstances of discovery and a chronology of actions | [DPGR r.38, p.21] |
| **Critical information infrastructure** | If designated CII: directives on classification, storage, incident management and DR; annual compliance report and audits | [CMCA ss.9–13, pp.14–16]; CII Regulations 2024 (not in `Kenya-Standards/`; check manually) |
| **Liability** | Fines up to KES 5m or 1% of turnover; a body corporate up to KES 50m, with principal officers personally liable unless they show due diligence. Record in the D-06 risk register | [DPA s.63, p.39]; [CMCA s.43, p.31] |

### 13.8 Privacy in logs

| Obligation | Backend implementation | Source |
|---|---|---|
| **Privacy in logs** | No personal data in application logs, or masked; audit logs access-controlled | InfoSec 11.14.10.1 |

---

## 14. Availability, resilience and performance

### 14.1 Availability target

The course sets "uptime of deployed systems is maintained at **99.999%**", supported by the datacentre and network standards (Course p.8). That allows about **5 minutes of downtime per year**. It needs **active-active deployment across two sites**, zero-downtime deployments and automated failover.

**How to apply it honestly:**
- In D-03, state the **availability SLO** for each service tier. For example, 99.999% for critical citizen transactions and 99.9% for back-office reporting.
- Record each tier's architecture and cost, and any formal deviation from the course figure, in D-18 or the risk register.
- Measure availability as **successful requests / valid requests** at the gateway, per month, with an **error budget**.
- The Data Centre and Networks Standards set **99.99%** as the infrastructure SLA [DC 15.0.3, p.17]; [NET 8.7(v), p.22]. Contract the infrastructure at 99.99% or better, and set each service SLO honestly against it (master §4.10.4 item 6).

### 14.2 Resilience design (InfoSec 9.3; GIF pp.47–49)

- **No single point of failure.** Critical systems "shall be designed to be resilient to single failures of infrastructure and application components" (InfoSec 9.3.3).
- At least two instances of every service behind a load balancer; database replication; a **DR site in Kenya** with defined RPO and RTO; **DR rehearsals at least yearly**.
- **Timeouts, retries with jitter, circuit breakers and bulkheads** on every outbound call (Std Annex 8, p.132).
- **Graceful degradation.** If a shared platform (payments, ID) is down, queue the work and tell the user, rather than failing outright (Course p.8, "error tolerance").
- **Business continuity and DR plan** (InfoSec 9.3.2), referenced in D-42 and D-43. Every service has a DR plan, and the data centre a failover or backup facility [ITG 11.4.1(c), p.19]; [DC 7.1.16, p.12].

### 14.3 Performance targets (defaults; confirm in D-03)

| Metric | Default target |
|---|---|
| Read API latency | p95 ≤ 300 ms, p99 ≤ 800 ms at the gateway |
| Write API latency | p95 ≤ 1 s |
| Throughput | Peak expected load × 2 sustained, without SLO breach |
| Batch windows | Completed within the agreed window with 30% headroom |
| Error rate | < 0.1% 5xx under peak load |

The course asks for short response times because "the successful use of an application is contingent upon the user-friendly and performance provision of data" (Course p.8). Annex 9 requires **load testing** (Std p.143) and asks "Is the maximum load (data and system usage) estimated?" for interfaces (Std p.145; Course p.71). The GIF SLA metrics are uptime, API latency, data freshness, incident response time and patching timelines (GIF p.49).

---

## 15. Observability, logging and audit

| Signal | Standard |
|---|---|
| **Traces** | **OpenTelemetry**, W3C `traceparent` propagated from the gateway through services and into stored procedure calls (`@CorrelationId`) |
| **Metrics** | RED (rate, errors, duration) per endpoint; USE (utilisation, saturation, errors) per resource; business KPIs |
| **Logs** | Structured JSON; correlation ID; **no secrets or personal data**; levels used consistently. Every API request logs the fields ICTA's rulebook names: request ID, ISO 8601 timestamp, client IP or key, user ID, endpoint and method, request and response sizes, processing time, status [ERP Annex 3 §3.4.1, p.41] |
| **Security event logs** | Logins, failures, privilege changes, access to Restricted data, policy denials, sent to the **SIEM** (GIF pp.110, 115). Also authentication attempts, authorisation decisions and failures, validation failures and rate-limit hits [ERP Annex 3 §3.2.2, p.39; §3.4.1, p.41] |
| **Audit trail** | Who, what, when, before and after, for every change to business data; **append-only, immutable storage**; admins cannot erase or disable logs of their own actions (InfoSec 11.14.10.2, 11.14.11; GIF p.49). Audit metadata unalterable by anyone, inspectable by external auditors [ERMS 7.14.1–7.14.6, p.20] |
| **Severity** | RFC 5424 syslog severities; 0–2 need immediate action, 3–4 are conditional [NET 8.8(iii)–(v), p.22] |
| **Preservable evidence** | Logs, audit trails and traffic data exportable with integrity, because law enforcement can issue preservation and production orders (30 days, extendable) [CMCA ss.50–51, pp.35–37] |
| **AI action log** (if agentic AI is used) | Complete, tamper-evident log of actions taken, tools invoked, data accessed and approvals given [GN-AI p.54] |
| **Integration logs** | Successes, errors, volumes, timestamps and recipients (Std Annex 8, p.132) |
| **Clock** | NTP-synchronised; one reference time source (InfoSec 11.14.13) |
| **Alerting** | Alerts on SLO burn rate, not raw thresholds; each alert links to a runbook |
| **Admin activity** | Administrator and operator activity logged and **regularly reviewed** (InfoSec 11.14.12) |

---

## 16. Testing

Std 6.3.1.28 (p.23): every requirement is tested, with test cases and procedures, and the minimum documents: **test plan, criteria, reports, defect/error report, change requests**. Annex 9 (pp.142–143) requires that every change is tested and documented, names the test types (unit, regression, load, UAT), lists the pre-conditions (hardware, software, data set-up), pass/fail criteria, test logs, issues log, summary and sign-offs, and asks you to include operations staff in testing for transition training (Course p.70).

| Level | Scope | Tools (examples) | Evidence |
|---|---|---|---|
| **Unit** | Domain logic, validators, mappers | xUnit/NUnit, JUnit, Pest/PHPUnit, Jest/Vitest, pytest | **D-15** (≥ 80% of domain logic) |
| **Database unit** | Every stored procedure: valid, invalid, boundary, concurrency, audit row written | **tSQLt** / **pgTAP** | D-15 |
| **Integration** | Service + real DB + broker in containers | Testcontainers | D-11, D-26 |
| **Contract (provider)** | Verify every consumer's Pact against the build | Pact | D-27, D-28 |
| **API functional** | Every endpoint and error case from the OpenAPI | Postman/Newman, REST-assured, Schemathesis | D-11, D-24 |
| **Security** | AuthN/AuthZ (role switching and object-level checks), injection, fuzzing, DAST, all **under written authorisation** [CMCA s.18(3)(a), p.20]; maker-checker cannot be bypassed [ERP 6.3.3, p.21] | ZAP API scan, Schemathesis, manual testing | **D-10** |
| **Privacy and compliance** | Consent record written and withdrawal honoured; each rights request runs on the right clock (7/14/30 days) and produces the output; retention and disposal jobs delete or anonymise, including in backups, and respect legal holds; notifiability tags drive the incident tool; data sharing sends only the minimum fields | API tests, DB tests, job runs | D-24, D-10 |
| **Records** | Records cannot be altered or deleted, even by admins; audit metadata unalterable; search never reveals hidden records; receipts carry reference, origin, destination and timestamps | DB and API tests | D-24 [ERMS 7.12.1, p.18; 7.14.1, p.20; 7.20.13, p.27] |
| **AI** (if any) | Bias, leakage and prompt-injection tests before launch and after each model change; human approval enforced on agent actions | Red-team and scripted tests | D-10 [GN-AI pp.40–41, 53–54] |
| **Performance: load, stress, soak** | Peak × 2; break point; 8–24 h soak for leaks | k6, Gatling, JMeter | D-26 (Annex 9 load testing) |
| **Resilience** | Kill instances, slow dependencies, fail over the DB | Chaos tooling in perf/UAT | D-26 |
| **Backup and DR** | Restore from backup; DR failover and failback within RTO and RPO | Runbook execution | D-26, D-43 |
| **Migration and conversion** | Data loads reconcile (counts, sums, samples); parallel runs if replacing a system; test files and cleansing; source kept until the destination is verified; verification by a team separate from the conversion team, with a baseline, acceptance criteria and an issue log; KNADS authorises disposal of source records | Reconciliation scripts | **D-29, D-44** [DIG 7.5, p.13; 7.7–7.8, pp.13–14]; [ERM 7.6, p.14] |
| **Interface** | Each external integration end to end in UAT with the partner | Partner sandboxes | **D-28** |
| **Regression** | The full automated suite on every release candidate | CI | D-26 |
| **UAT** | Business scenarios through the consuming systems, or a test harness / Postman collection for API-only projects; consuming-system owners sign | Scripted UAT | **D-30, D-31, D-32** |
| **Pilot** | Limited consumers or regions, or a feature flag | Gateway routing | D-33 |

**Test data** is chosen so that results are reliable and is protected; personal data outside production is masked, pseudonymised or synthetic (InfoSec 11.13.10, 11.10). Prefer synthetic or anonymised data; if identifiable data is unavoidable, document the lawful basis and protect it as in production [GN-AI p.41]; [GN-PET p.21]. **Conformance and certification:** the API passes conformance tests and interoperability certification before go-live (GIF pp.64, 69).

**Annex 9 checks (Std p.147):** trimmed filter inputs, every valid option tested, invalid data tested, **security tested by changing roles**. **Traceability** of requirement → test → result in D-24, with untested items listed (Std p.143).

---

## 17. CI/CD and software supply chain

1. Build from the MCDA's **secure, access-controlled repository** (InfoSec 7.1.7, 11.2). Restore dependencies from lockfiles; reproducible builds; pinned base images.
2. Format, lint and analysers; **module-header check** (D-12) for code and SQL; secret scanning.
3. Unit tests, database unit tests (tSQLt/pgTAP in a container) and integration tests; coverage gate.
4. Contract verification (Pact provider) and OpenAPI lint (Spectral, with a GoK API style ruleset); **breaking-change detection** between the contract and the last release (oasdiff).
5. **SAST, SCA, licence check, container scan, IaC scan, policy-as-code** (the GIF Secure DevSecOps Pipeline Pattern, GIF p.119).
6. Build the image → **CycloneDX SBOM** → **sign** (Sigstore cosign, or the HSM-backed key) → **provenance (SLSA Build L2+)** → private registry (GIF p.47).
7. Deploy to test via **GitOps** (Argo CD or Flux), with migrations applied by the pipeline. Run E2E/API, DAST and performance smoke tests.
8. Promote **the same signed artefact** to UAT, then production. Production requires **D-36**, CAB approval for the change, and the DBA's approval for migrations.

Map pipeline controls to **NIST SP 800-218 SSDF** (PO, PS, PW, RV) once, in D-10. The pipeline is also the evidence for ICTA's engineering baseline (version control, deployment automation, automated tests) [ERP 6.1.2.6, pp.16–17], and the SBOM doubles as the open-source inventory [ERP 6.1.2.4, pp.14–15].

**Supply chain.** Libraries, base images, database engines, gateways and vendor-built modules are ICT supply-chain components. Define their security requirements; require vendors to pass them to their own subcontractors; identify critical components (auth, crypto, payments, data access) for extra scrutiny; and check that what is delivered meets the requirements. The SBOM, signatures and provenance are the evidence (InfoSec 13.1.3.1–13.1.3.5). Prefer open-standards, vendor-neutral components (GEA pp.39, 142).

---

## 18. Release and deployment

### 18.1 Before production

| Step | Evidence | Source |
|---|---|---|
| Testing complete, baseline set, approvals | D-24 to D-35 | Std 6.3.1.28, p.23; Annex 9, p.143 |
| Security and privacy verification; GIF compliance gates (legal, semantic, architecture, security) | D-10 + gate approvals | Std Annex 9, p.139; GIF pp.58–59 |
| API registered in the Government API Catalogue; documentation and SLA published | Catalogue entry | GIF pp.63–64 |
| **Formal authorization that the Standards have been met** | **D-36** | Std Annex 9, p.139 |
| Implementation plan: tasks, owners, order, dependencies, risks, contingency, data imports, configuration (security roles, secure repositories, **scheduled backups**), validation of functionality and data | **D-37** | Std Annex 9, pp.143–144; Course pp.70–71 |
| Communication plan: CAB, operations, **infrastructure teams for backup and recovery**, client services, consuming-system owners | D-38, D-47 | Std Annex 9, pp.143–144 |
| **GEA ARB milestone review** (pre-deployment), where the project is under Full review | ARB record filed with D-36 | GEA p.212 |
| **DPIA submitted to the ODPC at least 60 days before** personal-data processing starts; DPIA actions closed | D-10 | [GN-DPIA 9.B, p.10]; [DPA s.31, p.21] |
| ODPC registrations current; processor contracts and DSAs signed | D-49 | [DPA ss.18, 42, pp.15, 28]; [DSC 3.5, pp.10–12] |
| Incident runbook covers both clocks: NC4 within 24 hours, ODPC within 72 hours; notifiability tags in D-20 | D-42, D-20 | [CMCA s.40, p.30]; [DPA s.43, p.29]; [DPGR r.37, p.21] |
| Retention schedule approved (KNADS for records); disposal and legal-hold jobs tested | D-20, D-26 | [DPGR r.19, p.13]; [ERM 7.7.1–7.7.2, p.15] |
| Go-live decision | D-48 | Std Annex 9, p.144 |

### 18.2 Deployment pattern

- **Blue-green or canary**, with automated rollback on SLO regression. Record the rollback in D-37 as the change's **fall-back procedure**, with who decides to abort and how to recover (InfoSec 11.13.6–11.13.7).
- **Expand/contract database migrations**, so a rollback never needs a destructive schema change.
- **Feature flags** to decouple deploy from release.
- **Consumer communication** for any contract change: changelog, deprecation headers, notice period (GIF p.64).
- After go-live: **Systems and Applications Register** entry (Std 6.3.1.30, p.23; D-51) and the government application portfolio catalogue entry (GEA p.133).

---

## 19. Operations, stabilisation and maintenance

- **Runbooks** for every alert; on-call rota; incident severity levels and an escalation matrix; post-incident reviews (InfoSec 11.14.1–11.14.7). The incident runbook starts **both clocks** where they apply: NC4 within 24 hours [CMCA s.40, p.30] and ODPC within 72 hours [DPA s.43, p.29]. Incidents carry a unique reference, with 3-tier support [ERP 6.4.2–6.4.3, p.23].
- **SLA and SLO reporting** monthly: uptime, latency, data freshness, incident response time, patching timelines (GIF p.49).
- **Stabilisation:** about 4 weeks for large projects and 1–2 for small ones (Std p.144); the course says 2–6 weeks (Course p.71). In-scope fixes only. Issues log Level 1 (project team) and Level 2 (operations tickets) (Std p.145; D-52, D-53).
- **Handover to operations** (D-43; Std 6.3.1.37, p.26): architecture, runbooks, the batch job register, backup and restore and DR procedures, the key and certificate register, access lists, monitoring dashboards, vendor contacts.
- **Maintenance** in-house by default (Std 6.3.1.34, p.25): monthly patching, runtime LTS upgrades before end of support (Std 6.3.1.33), annual DR test, annual security audit (D-57), annual maintenance report (D-58), annual condition report for the application register (Std 6.3.1.30.4, p.24).
- **Change management** after go-live through the **SCMC** (Std 6.3.1.31, p.25). Small changes (≤ 1 month of effort / ≤ $15,000) need a logged request, documented and dated changes, and local maintenance standards. Large ones (> 12 months / > KES 15 million) go through the full systems development phases. Every change also meets InfoSec 11.13: impact assessed and tested, security requirements re-verified, deployment and fall-back plans, documentation and continuity plans updated, and an **audit log of changes** retained (InfoSec 11.13.1–11.13.9; InfoSec 7.2.1).
- **Access reviews** of service accounts, database logins, gateway keys and cloud-console users, at least quarterly (InfoSec 11.6–11.7); leavers revoked immediately [CMCA s.41, p.30]; API keys rotated quarterly [ERP Annex 3 §3.2.1, p.38]. User access is granted only after role training [ERP 6.2.1.1(b), p.18].
- **Rights and complaints:** the request register is monitored against its clocks; evidence for an ODPC complaint is retrievable within 21 days [DPCR r.11, p.6].
- **Acceptance and support:** the **Final System Acceptance Certificate** needs UAT signed off and all Critical and High defects closed; vendor support then runs at least 6 months [ERP 6.4.7, p.23].
- **Retirement:** API deprecation and catalogue removal (GIF p.64); data retention and disposal (Std 6.3.1.38–6.3.1.41, pp.26–27). Records are migrated only after the destination is verified and disposed of only under KNADS authority [ERM 7.6, p.14]; cloud exit in open formats with certified deletion, including backups [CLOUD 8.7, 8.10, pp.19–20]; [ERP 6.1.2.5, pp.15–16].
- **Formal closure:** handover and sign-off, knowledge transfer, lessons learned and an end-project report; regular system audits with ICTA [ITG 10.5, p.18; 11.6.1(c), p.20].

---

## 20. Phase-by-phase build plan

### Phase 2: Build

| Step | Activity | Evidence |
|---|---|---|
| 0 | Gate 0 (§3), including the ARB decision (GEA pp.211–212), the Kenyan compliance triggers (0.17), registrations and contracts (0.18), and the DPIA submission date, at least 60 days before go-live [GN-DPIA 9.B, p.10]. Repo; CI; IaC for dev/test; secrets manager; SQL templates; header checks; CODEOWNERS (DBA, leads) | D-12 templates, D-18, D-14 register opened |
| 1 | **Walking skeleton:** gateway → one authenticated endpoint → service → stored procedure → DB, with audit row, trace, metrics, a deployed pipeline and a DAST smoke test | First D-15, D-16 |
| 2…n | Vertical slices by requirement: contract → tests (unit, DB, contract) → procedures → service → walkthrough (with DBA as needed) | D-11, D-12, D-13, D-14, D-15, D-16, D-19, D-20 |
| n | Integrations with sandboxes of partners and shared platforms; retry, alerting and logging per Annex 8 | D-28 draft |
| n | Privacy and records services: consent store, rights request register with clocks, retention and disposal engine, records capture, notifiability tags (§13) | D-20, D-24 draft |
| n | Non-functional hardening: performance baseline, resilience, backup and restore test, security fixes | D-10 draft |
| End | Build complete; updated system test plan; preliminary implementation plan; readiness approval | D-21, D-22, **D-23** |

### Phase 3: Testing

| Activity | Evidence |
|---|---|
| Test cases per requirement, traceability, criteria | D-24, D-25 |
| System tests and defect report; regression | D-26 |
| Integrated, interface and contract tests with consumers and partners | D-27, D-28 |
| Load, stress, soak, resilience, DR tests | D-26 |
| Data conversion and parallel runs (if replacing a system) | D-29 |
| Penetration test under written authorisation (InfoSec 7.1.5; [CMCA s.18(3)(a), p.20]), ASVS verification, DPIA actions (GIF p.108), GIF compliance gates (GIF pp.58–59) | **D-10** |
| Privacy, records and AI tests (§16) | D-24, D-26 |
| UAT (business users and consuming-system owners) | D-30, D-31, D-32 |
| Pilot (subset of consumers, regions or traffic) | D-33 |
| Baseline; approvals; **Standards met** | D-34, D-35, **D-36** |

### Phase 4: Implementation and training

| Activity | Evidence |
|---|---|
| Final implementation plan with cut-over, data loads, scheduled backups, validation scripts | D-37 |
| Communication and announcements (CAB, operations, infrastructure, consumers) | D-38, D-47 |
| Training: operations staff, support desk, consuming-system developers (developer portal and sandbox) | D-39, D-46 |
| Developer documentation (API reference, onboarding guide), systems manual, operations manual with job register | D-40, D-41, D-42 |
| Handover to operations; data conversion verification (independent team [DIG 7.8.1, p.14]); service accounts and roles, user access only after training [ERP 6.2.1.1(b), p.18] | D-43, D-44, D-45 |
| Licences and SLAs (DB, runtime support, hosting, gateway, partners) | D-49 |
| Go-live decision; release; register entries | D-48, D-51 |

### Phase 5: Post-implementation and closure

| Activity | Evidence |
|---|---|
| Stabilisation log, weekly summary | D-52, D-53 |
| Certificate of completion; post-implementation review, including security, privacy and SLO outcomes | D-50, D-54 |
| Closure report; KPIs (availability, latency, transaction volumes, consumer adoption) and review plan | D-55, D-56 |
| Recurring: security audit; maintenance report; DR test; condition report | D-57, D-58 |

---

## 21. Definition of Done

### 21.1 Story / pull request

- [ ] Requirement and change IDs referenced
- [ ] OpenAPI updated **before** the code; no unapproved breaking change (oasdiff is green)
- [ ] Data access through stored procedures (or under the approved D-18 deviation); procedures follow the template, with session and batch parameters
- [ ] Object-level authorisation enforced and tested by role switching
- [ ] Input validated at the API and in the procedure; errors as Problem Details from the error catalogue
- [ ] Module header and change line (code and SQL); in-line comments; no unapproved hard-coding
- [ ] Unit, DB-unit and contract tests pass; integration test added for new I/O
- [ ] Logs structured, with no personal data; audit rows written for business changes; traces propagated
- [ ] Migration is backward-compatible and reviewed by the DBA if complex
- [ ] Docs and runbooks updated; walkthrough recorded (BSA, Team Lead, DBA if needed)
- [ ] Identifiers, comments, DB field names and log messages in English [ERP 6.1.2.6(f), p.17]
- [ ] Any new personal-data field: in D-20 with lawful basis, classification, retention and notifiability tag; covered by the privacy notice and the rights export [DPA s.41, p.27]; [DPGR r.37, p.21]
- [ ] Errors use the ICTA codes; logs carry the ICTA fields [ERP Annex 3 §3.4.1, p.41; §3.5, p.42]

### 21.2 Release candidate

- [ ] Threat model current (reviewed this phase) and every high threat mitigated or risk-accepted
- [ ] Phase 3 evidence complete; ASVS level and API Top 10 verified; pen test closed
- [ ] Load, soak, resilience and DR tests meet the SLOs; backups restored successfully
- [ ] GIF gates passed (legal/DSA, semantic, architecture, security); API catalogue entry ready
- [ ] SBOM, signatures and provenance present; images from the private registry only
- [ ] Monitoring, alerts and runbooks live in production before traffic
- [ ] DPIA submitted to the ODPC at least 60 days before processing starts [GN-DPIA 9.B, p.10]; registrations, processor contracts and DSAs in place
- [ ] Consent, rights-request, retention, legal-hold and records tests passed (§13, §16)
- [ ] Incident runbook has the 24-hour NC4 and 72-hour ODPC steps [CMCA s.40, p.30]; [DPA s.43, p.29]
- [ ] Hosting meets the Cloud Standard (Kenya, accredited provider, GoK keys) [CLOUD 6.2–6.13, p.12]
- [ ] **D-36 signed**; CAB approved; DBA approved migrations

---

## 22. D-documents: applicability for a backend

| ID | Backend note |
|---|---|
| D-03 | For an API-only system, include **consumer requirements** (which systems, volumes, latency, data needed and the legal basis). |
| D-12 / D-13 | Apply to **SQL modules too** (procedures, functions, triggers, migration scripts). |
| D-14 | Includes constants in SQL (status codes, limits). Prefer reference tables. |
| D-17 | Usually *Not applicable* for an API-only backend (no client-side code). State that in the tracker. |
| D-18 | Required if not .NET + SQL, or if stored procedures are not used for all data access. |
| D-20 | The full data dictionary, with classification (one mapping of the four schemes, master §4.10.4 item 5), lawful basis, retention, notifiability tag [DPGR r.37, p.21], localisation flag and the semantic asset mapping. It also feeds the RoPA [GN-POL p.20]. |
| D-10 | Also holds the Kenyan trigger list (Gate 0.17), the DPIA and its ODPC submission date, test authorisations [CMCA s.18(3)(a), p.20], AI assessments and the liability entries. |
| D-28 | **Always applicable**: every integration and API consumer. |
| D-29, D-44 | Applicable when replacing or migrating from a legacy system. |
| D-31 | UAT for API-only projects is scenario-based, run through consuming systems or a test harness, and signed by the consuming-system owners and the business owner. |
| D-39, D-46 | Training targets operations, the support desk and consuming-system developers. |
| D-40 | User documentation = the developer portal, API reference and onboarding guide. |
| D-42 | Must include the **batch and scheduled job register**, backup and restore, DR and key rotation procedures, the incident runbook with both notification clocks, log preservation and export, and the rights-request procedure. |
| D-45 | Service accounts, API clients and keys, and admin roles: the key register under Annex 8. |
| D-49 | DB, runtime and OS support contracts, hosting/cloud SLA, gateway, partner SLAs. Also: ODPC registration certificates, processor contracts, DSAs, the vendor's ICTA accreditation, source-code assignment and escrow terms [ERP 6.1.2.4–6.1.2.5, pp.14–16], and the cloud contract terms [CLOUD 6.15, p.13]. |

---

## 23. Common mistakes

1. **Building the UI's backend without an OpenAPI contract**, which ends in a chatty, unversioned API that mobile apps cannot evolve with.
2. **Granting the application's DB account table rights** "temporarily". It defeats the Annex 9 stored-procedure control.
3. **Object-level authorisation missing** (BOLA). This is the most common serious API flaw.
4. **Integrating directly with another agency's database or endpoint** with no DSA or GIP mediation.
5. **No idempotency**, so mobile retries create duplicate applications or payments.
6. **Personal data in logs**, or logs that admins can delete.
7. **Claiming 99.999% without a second site**, failover tests or zero-downtime deployment.
8. **Backups never restored in a test.**
9. **Breaking API changes inside a major version**, which break installed mobile apps.
10. **Public multi-tenant cloud with personal data abroad**, without a risk assessment, an exception or a transfer basis. For a critical application it is not allowed at all [CLOUD 6.2, p.12].
11. **No rights workflow**, so access requests miss the 7-day deadline [DPGR r.9, p.8] and portability exports are improvised.
12. **Retention as a policy document only.** Without disposal jobs and legal holds, data is kept too long or records are deleted unlawfully [DPGR r.19, p.13]; [ERMS 7.17, pp.22–23].
13. **Admin can edit or delete records or audit rows**, which breaks records law and ruins the evidence [ERMS 7.1.4, p.12; 7.14.1, p.20].
14. **Submitting the DPIA late.** It is due at the ODPC 60 days before processing starts [GN-DPIA 9.B, p.10].
15. **Only one incident clock.** An attack that exposes personal data needs both the 24-hour NC4 report and the 72-hour ODPC notice.
16. **Testing tools run without written authorisation**, which can be an offence [CMCA s.18(3)(a), p.20].

---

## 24. References

### ICTA and Kenyan sources

| Ref | Source | Used for |
|---|---|---|
| Std | ICTA.6.003:2023 (local PDF): 6.3.1.18–6.3.1.41 (pp.19–27); 6.5.21 (p.36); 10.3.10 (p.47); **Annex 8 (pp.131–133)**; **Annex 9 (pp.134–147)** | Everything |
| Course | Course PDF: pp.8–9 (99.999% availability, error tolerance, four-tier, separation of business and data logic), p.13 (JSON/XML, data security), **pp.61–62 (integration dimensions, API keys, integration methods)**, pp.69–71 (coding, testing, implementation, stabilisation) | Architecture, integration |
| InfoSec | ICTA-3.003:2023 Information Security Standard (`Information Security Standard 2023.pdf`): 5.4 (security in projects), 7.1–7.3 (dev, environments, cloud), 9.2–9.4 (classification, continuity, vulnerabilities), 10.3 (malware), **10.4 (APIs)**, 11.2–11.7 (access), 11.10, 11.11–11.12 (log-on, privileged utilities), 11.13–11.14 (change, incidents, logging), 12 (cryptography), 13.1.3 (supply chain), 14.4 (privacy) | Security |
| GIF | ICTA GIF:001:2025 Government Interoperability Framework, 3rd ed. (`Government Interoperability Framework GIF 2025.pdf`): **pp.38–69** (technical interoperability, GIP, patterns, decision tree, API lifecycle, onboarding), **pp.107–119** (DPIA, security view, classification, security patterns), pp.162–166 (standards catalogue) | APIs, integration, security |
| GEA | ICTA GEA:001:2025 Government Digital Enterprise Architecture, 3rd ed. (`Government Enterprise Architecture GEA 2025.pdf`): pp.38–39 (principles), pp.127–133 (application architecture, API-led, shared platforms, portfolio catalogue), pp.140–143 (technology principles, residency, shared infrastructure), pp.211–212 (architecture compliance, ARB, dispensation) | Architecture, compliance review |
| ODPC (`Kenya-Standards/ODPC/`) | **DPA** Data Protection Act 2019: ss.18, 25–43, 48–50, 63 (pp.15–39) · **DPGR** General Regulations 2021: rr.4–50 (pp.4–26) · **DPRR** Registration Regulations 2021: rr.4, 13, Third Schedule (pp.5, 13) · **DPCR** Complaints Regulations 2021: r.11 (p.6) · **DSC** Data Sharing Code 2025: 3.2–3.8, 4 (pp.7–14) · guidance notes **GN-CON** (pp.8–10), **GN-DPIA** (pp.8–10), **GN-CHD** (pp.20, 30), **GN-BIO** (pp.30, 33), **GN-AI** (pp.40–54), **GN-ET** (p.21), **GN-PET** (pp.21–23), **GN-XB** (pp.15–27), **GN-DPO** (p.20), **GN-POL** (p.20), **GN-PS** (pp.13–26), **GN-REG** (p.20) | Privacy services, rights, consent, DPIA, AI, biometrics, transfers, sharing |
| NC4 (`Kenya-Standards/NC4/`) | **CMCA** Computer Misuse and Cybercrimes Act 2018 (Gazette text; check later amendments): ss.9–13 CII (pp.14–16), s.18(3) authorised testing (p.20), ss.40–41 reporting and leavers (p.30), s.43 liability (p.31), ss.50–51 preservation orders (pp.35–37). CII Regulations 2024 are not in the folder. | Security testing, incidents, logs |
| CA (`Kenya-Standards/CA/`) | **KICA** Cap 411A (Rev. 2020): ss.83D–83O e-records and e-signatures (pp.57–60) · **KICA-CP** Consumer Protection Regulations 2010: rr.7–8 complaints, r.17 opt-in marketing (pp.4–9) · **COP** Child Online Protection guidelines: 8.2.9 (p.8) | E-records, e-signatures, marketing messages, complaints, children |
| Laws (`Kenya-Standards/Laws/`) | **ATI** Access to Information Act 2016: ss.9, 11, 17–18 (pp.11–15) · **ATI-R** Regulations 2023: rr.9, 12, 22–23 (pp.6–13) | Records, disclosure, ATI requests |
| ICTA (`Kenya-Standards/ICTA/`) | **ERP** ICTA.6.1.001:2026: 6.1.2.1–6.1.2.6 (pp.13–17), 6.1.3 (p.18), 6.2.1.1 (p.18), 6.3.3 (p.21), 6.4.2–6.4.7 (p.23), 6.6.2 (p.25), Annex 3 API rules (pp.37–42), Annex 4 data (pp.43–46) · **CLOUD** ICTA-8.003:2023: 6.2–6.15, 8.1–8.12 (pp.12–21) · **DC** ICTA.2.2.002:2023: 7.1.16, 15.0.3 (pp.12, 17) · **NET** ICTA.2.1.003:2023: 8.7–8.9 (pp.22–23) · **ERM** 7.2–7.7 (pp.12–15) · **ERMS** 7.1–7.29 (pp.12–30) · **DIG** 7.5–7.8 (pp.13–14) · **HC** 9.1.4.2.2, Annex A.4 (pp.22, 35–37) · **ITG** 9.5(h), 10.5, 11.4, 11.6.1, 14.3 (pp.16–22) · **KS2952** clause 11 (pp.48–60) | API rules, hosting, availability, logging, records, migration, vendor terms |
| Standards playbook | [`PLAYBOOK-3S-Web-Backend-Standards.md`](PLAYBOOK-3S-Web-Backend-Standards.md): the international standards adopted (ASVS 5.0.0 level, API Security Top 10 2023, SSDF, SLSA, CycloneDX, OpenAPI), the `S3-…` requirement IDs with evidence and gates, and the go-live checklist for a government API | Requirements, verification, go-live |
| Development playbook | [`PLAYBOOK-3D-Web-Backend-Development.md`](PLAYBOOK-3D-Web-Backend-Development.md): choosing among Laravel, Node.js (Express/NestJS) and Django; stored procedures behind a repository in each; module headers, lint and test configuration, CI gates, review checklists and the code-level Definition of Done | Coding, review, CI |
| Master | `ICTA-Systems-Applications-Playbook.md` §4.10 holds the full obligation tables (A–M), the conflicts (§4.10.4) and the source defects (§4.10.5) | Cross-reference |
| Geospatial standards | [`PLAYBOOK-GEO-S-Geospatial-Standards.md`](PLAYBOOK-GEO-S-Geospatial-Standards.md): the shared geospatial standards playbook (written 2026-12-09). Apply it **only if** the system uses maps or location data: the `GEO-…` requirements (SDI, coordinate reference systems, formats, OGC services and APIs, metadata, location privacy, map-service security, map accessibility) and the pre-release checklist for publishing a map service, with OGC compliance testing. The development playbook [`PLAYBOOK-GEO-D-Geospatial-Development.md`](PLAYBOOK-GEO-D-Geospatial-Development.md) (written 2026-12-09) gives the coding rules, mainly PostGIS and GeoServer for spatial tables and map services | Maps and location data |
| Platforms | [KRA GavaConnect developer portal](https://developer.go.ke/) and other shared government platforms named in the blueprint | Reuse |
| ICTA | [ICTA standards](https://icta.go.ke/standards): check editions at project start | Edition control |

### Certifications for this playbook

Full catalogue, with the Kenyan basis for each, in master playbook §4.11. Links checked 2026-12-03; confirm fees and exam windows on the issuer's site. Apart from the ICTA accreditation and the organisational registrations, these are recommended, not mandated; use them to staff D-06 roles and to set competence requirements in vendor contracts (D-49).

| Certification (issuer) | Who on the team | Why it matters for this playbook | Cost | Register |
|---|---|---| --- |---|
| **ICTA accreditation of ICT professionals** (ICTA) | Every government ICT professional on the project; vendor professionals | Required for staff on critical applications (Std 6.3.1.27(a), p.23) and for ICT professionals generally [ITG 14.3(f), p.22] | Paid (KES), registration + yearly fee by category [HC Annex A.19, p.174]: Technician 600 + 500; Graduate 1,000 + 1,000; Practitioner 2,000 + 1,000; Professional 5,000 + 3,000 | [ICTA Professional Accreditation portal](https://professionals.icta.go.ke/) ([application process](https://professionals.icta.go.ke/application-process)) |
| **ICTA supplier accreditation** (ICTA) | The vendor, for a vendor build | Gate 0.18 [ITG 11.4.4, p.19] | Paid (KES): KES 15,000–30,000, by ICTA category | [ICTA Accreditation portal (suppliers)](https://accreditation.icta.go.ke/) |
| **CSSLP** (ISC2) | Backend tech lead, security lead | Secure SDLC: threat model (§12), secure coding (§11), supply chain (§17) [HC 9.1.4.2.2, p.22] | Paid: US$599 | [ISC2 CSSLP](https://www.isc2.org/certifications/csslp) |
| **BSCP** (PortSwigger) / **OSWE** (OffSec) | API security testers; senior reviewer | API Top 10 testing, fuzzing and white-box review (§12.2, §12.5) | Paid: US$99, plus a Burp Suite Professional licence; Paid: WEB-300 course + exam bundle, US$1,749 list | [PortSwigger BSCP](https://portswigger.net/web-security/certification); [OffSec OSWE / WEB-300](https://www.offsec.com/courses/web-300/) |
| **Security+** (CompTIA) | All backend developers | Baseline security knowledge (InfoSec 7.1.9–7.1.11) | Paid: US$425–439 (2026 US retail; SY0-801 launched 17 Nov 2026, SY0-701 open until 11 Jun 2027) | [CompTIA Security+](https://www.comptia.org/en/certifications/security/v8/) ([voucher store](https://store.comptia.org/)) |
| **CKA** then **CKS** (Linux Foundation / CNCF) | Platform / DevOps engineers | Hardened Kubernetes or OpenShift, signed images, policy-as-code (§9.2; GIF p.47) | Paid: US$445 each for CKA and CKS (2026 list price; bundle prices change with promotions) | [Linux Foundation certification catalog (CKA, CKS)](https://www.linuxfoundation.org/certification) |
| **DP-300** (Microsoft) or **EDB PostgreSQL Essentials / Advanced** | DBA | Stored procedures, functions and triggers, performance, backup and DR (§6) [HC 9.1.3.2, p.21] | Paid: Microsoft exam priced by country; EDB exams priced on its site | [Microsoft DP-300](https://learn.microsoft.com/en-us/credentials/certifications/resources/study-guides/dp-300); [EDB certification exams](https://www.enterprisedb.com/training/certification-exams) |
| **ISO/IEC 27001 Lead Implementer** (PECB) | Security lead | The ISMS behind InfoSec and hosting controls (§9, §12) [DC 12.0.1, p.17] | Paid: exam US$1,000 + certification US$500 (bundled with partner training) | [PECB ISO/IEC 27001 Lead Implementer](https://pecb.com/en/education-and-certification-for-individuals/iso-iec-27001/iso-iec-27001-lead-implementer) |
| **ISO 22301 Lead Implementer** (PECB) | Operations / DR owner | RPO/RTO, DR site and DR tests (§6.5, §14.2) [DC 7.1.16, p.12] | Paid: exam US$1,000 + certification US$500 (bundled with partner training) | [PECB ISO 22301 Lead Implementer](https://pecb.com/en/education-and-certification-for-individuals/iso-22301/iso-22301-lead-implementer) |
| **CISA** (ISACA) | Internal audit / QA | Annual security audit (D-57) and evidence reviews (Std 6.3.1.35, p.26) | Paid: US$575 member / US$760 non-member, + US$50 application | [ISACA CISA](https://www.isaca.org/credentialing/cisa/get-cisa-certified) |
| **CIPT** (IAPP) | Developer or architect owning the consent store, rights register and retention engine | §13 [DPA s.41, p.27] | Paid: US$550 + US$250 maintenance fee (waived for IAPP members) | [IAPP CIPT](https://iapp.org/certify/cipt) |
| **CRM**, Certified Records Manager (ICRM) | Records management officer | Records capture, retention, disposal and legal holds (§13.6) [ERMS 7.17, pp.22–23] | Paid: US$100 application + a fee per exam part (6 parts) | [ICRM: applying for the exam](https://www.icrm.org/node/9) |
| **AIGP** (IAPP) | AI owner, if the backend hosts or calls AI | §13.4 [GN-AI pp.40–54] | Paid: US$649 member / US$799 non-member | [IAPP AIGP](https://iapp.org/certify/aigp) |
| **ISTQB CTFL** (+ security test modules) | Testers | Std 6.3.1.28 and Annex 9 test duties; §16 | Paid: fee set by each exam provider | [ISTQB certifications](https://istqb.org/certifications/) ([exam providers](https://istqb.org/exam-providers/)) |
| **ITIL 4 Foundation** (PeopleCert) | Operations, change manager | CAB, change control and incident handling (§18–§19; InfoSec 11.13) | Paid: ITIL Foundation (Version 5) from US$690 | [PeopleCert ITIL](https://www.peoplecert.org/browse-certifications/it-governance-and-service-management/ITIL-1) |
| **TOGAF** (The Open Group) | Application Architect, if the backend is delivered on its own | Architecture Brief for the ARB (Gate 0.15; GEA pp.211–212) | Paid: Part 1 (Foundation) US$405–435; Part 2 extra | [The Open Group TOGAF certification](https://www.opengroup.org/certifications/togaf-certification-portfolio) |
| **PMP** (PMI) / **PRINCE2** (PeopleCert); **PSM I** (Scrum.org) | Project Leader; Scrum Master (a standalone backend has its own plan and cadence) | [ITG 9.5(g)–(h), p.16] | Paid: PMP US$425–445 member / US$675 non-member (PMI raised fees on 6 Aug 2026; sources differ on the member fee, so confirm on pmi.org); PRINCE2 7 Foundation from US$701 (PeopleCert 2026 listing; regional prices vary); PSM I US$200 | [PMI PMP](https://www.pmi.org/certifications/project-management-pmp); [PeopleCert](https://www.peoplecert.org/); [Scrum.org PSM](https://www.scrum.org/courses/professional-scrum-master-training) |
| **CISSP**, Certified Information Systems Security Professional (ISC2) | Information Security Specialist or security lead | Broad security management for the backend and its data (InfoSec Standard; §12). Tenders often ask for "CISSP or CISA" (master §4.12) | Paid: US$749 exam (Americas list; set by region), plus an annual maintenance fee | [ISC2 CISSP](https://www.isc2.org/certifications/cissp) |
| **Azure DevOps Engineer Expert (AZ-400)** (Microsoft). Retires 1 Feb 2027; successor AZ-401 | DevOps engineer | CI/CD and supply chain (§17) and release (§18) | Paid: about US$165 (US price; set by country) | [Microsoft DevOps Engineer Expert](https://learn.microsoft.com/en-us/credentials/certifications/devops-engineer/) |
| **Oracle Database SQL Certified Associate (1Z0-071, or the newer 1Z0-171)** (Oracle University) | Backend developers and DBA, where the database is Oracle | Database standards (§6) and the Annex 9 database duties (Std Annex 9, pp.134–147). Answers tenders that ask for "Oracle Certified" backend staff | Paid: US$245 per attempt (US; set by country) | [Oracle University](https://education.oracle.com/) |
| **CDMP**, Certified Data Management Professional (DAMA International) | Database and metadata engineer, data steward | Data dictionary, metadata and data quality for the database (§6) and records (§13); the category 7 standards in `Data-Analytics-Standards/` | Paid: US$311 per exam (US$300 + US$11 online proctoring) | [DAMA CDMP exams](https://dama.org/certification/exams/) |
| **GISP**, Certified GIS Professional (GIS Certification Institute) | GIS specialist, **only if** the backend stores or serves spatial data (PostGIS, GeoServer) | The shared geospatial set (`Geospatial-Standards/`, master "Shared geospatial set"): OGC services, coordinate reference systems, spatial metadata | Paid: US$200 portfolio review + US$250 exam in North America, US$300 elsewhere (applies in Kenya; confirmed 2026-12-04) + US$95 a year maintenance from year 2 | [GISCI: become a GISP](https://www.gisci.org/Want-to-be-a-GISP/Become-a-GISP) |

**Free options** (master §4.11 C). No accredited certification is currently free (ISC2's free CC programme closed on 20 May 2026). Free **certificates of completion** (training evidence, not certification) and free preparation: [OpenSSF LFD121](https://openssf.org/training/courses/) (all developers); [PortSwigger Web Security Academy](https://portswigger.net/web-security) (API and web attack labs, preparation for BSCP); [ISTQB syllabi](https://istqb.org/certifications/). **All certifications in the table are paid**; costs are the issuers' list prices on 2026-12-03. Free but unaccredited certification: SCRUMstudy SFC (agile basics).

### Industry standards

- [OWASP ASVS 5.0](https://owasp.org/www-project-application-security-verification-standard/) · [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) · [OWASP Top 10:2025](https://owasp.org/Top10/) · [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/)
- [OpenAPI Specification](https://spec.openapis.org/oas/) · [AsyncAPI 3.0](https://www.asyncapi.com/docs/reference/specification/v3.0.0) · [Spectral](https://github.com/stoplightio/spectral) · [oasdiff](https://github.com/oasdiff/oasdiff) · [Pact](https://docs.pact.io/) · [Schemathesis](https://schemathesis.readthedocs.io/)
- [RFC 9457: Problem Details](https://www.rfc-editor.org/rfc/rfc9457) · [RFC 9745: Deprecation header](https://www.rfc-editor.org/rfc/rfc9745) · [RFC 8594: Sunset header](https://www.rfc-editor.org/rfc/rfc8594) · [RFC 9700: OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700) · [RFC 8705: OAuth mTLS](https://www.rfc-editor.org/rfc/rfc8705) · [RFC 9116: security.txt](https://www.rfc-editor.org/rfc/rfc9116)
- [tSQLt](https://tsqlt.org/) · [pgTAP](https://pgtap.org/) · [Testcontainers](https://testcontainers.com/) · [k6](https://k6.io/)
- [OpenTelemetry](https://opentelemetry.io/) · [Google SRE book](https://sre.google/sre-book/table-of-contents/) · [The Twelve-Factor App](https://12factor.net/)
- [NIST SP 800-218 SSDF](https://csrc.nist.gov/projects/ssdf) · [SLSA](https://slsa.dev/) · [CycloneDX](https://cyclonedx.org/) · [Sigstore](https://www.sigstore.dev/) · [Open Policy Agent](https://www.openpolicyagent.org/)
- [Conventional Commits](https://www.conventionalcommits.org/) · [Semantic Versioning](https://semver.org/)

> **Keep this playbook current.** Re-check at each project start: the ICTA standards page (a newer Systems & Applications Standard may change Annex 9), the GIF standards catalogue and API guidelines, OpenAPI and ASVS versions, runtime LTS calendars, the ODPC's guidance notes (several date from November 2026), and Kenya Law for amendments to the Acts in `Kenya-Standards/`. Record changes in the tracker's Read Me.
