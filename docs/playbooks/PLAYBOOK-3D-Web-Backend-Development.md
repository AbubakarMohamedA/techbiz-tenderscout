# Playbook 3D: Web Backend Development

**How the code of a government web backend is written in Laravel (PHP), Node.js (Express and NestJS) and Django (Python), under ICTA.6.003:2023**

| | |
|---|---|
| **Category** | 3. Web backend: server-side application, APIs, business rules, database, integrations, scheduled and batch jobs |
| **Sits under** | [Playbook 3 (Web Backend)](PLAYBOOK-3-Web-Backend.md), which decides *what* is delivered and *when* (Gate 0, architecture, the Annex 9 and stored-procedure position, D-documents, release), and [Playbook 3S (Web Backend Standards)](PLAYBOOK-3S-Web-Backend-Standards.md), which decides *which external rules the product must meet* (the `S3-…` requirement IDs). **This file decides how the code is written** in each framework |
| **Frameworks covered** | **Laravel 13.x** on **PHP 8.5** (Laravel 13 supports PHP 8.3–8.5; security fixes until 17 Mar 2028). **Node.js 26 LTS** (latest LTS 26.15.0, security release, 9 Dec 2026) with **TypeScript**, **Express 5.x as `@nestjs/platform-express` pins it** and **NestJS 12.x**. **Django 6.1.4** with **Django REST Framework** on **Python 3.14**; **Django 6.2 LTS** (due April 2027) is the planned upgrade target. All checked on the web and in the local release pages on **2026-12-05** (§3.2) |
| **Governing standard** | Government ICT Standard **ICTA.6.003:2023 Systems & Applications Standard**, Third Edition (`Systems & Applications Standard 2023.pdf`), especially 6.3.1 (pp.13–27), **Annex 8 System Integration** (pp.131–133) and **Annex 9 Coding Standards** (pp.134–147) |
| **Sources** | `Backend-Standards/Development/` (`Laravel-PHP/`, `Nodejs/`, `Django-Python/`) and `Backend-Standards/SOURCES.md` (section "Development/") |
| **Companion files** | `ICTA-Systems-Applications-Playbook.md` (master playbook) · `PLAYBOOK-3-Web-Backend.md` (category playbook) · `PLAYBOOK-3S-Web-Backend-Standards.md` (standards playbook; requirement IDs `S3-…`) · `Information Security Standard 2023.pdf` · `Government Interoperability Framework GIF 2025.pdf` · `Government Enterprise Architecture GEA 2025.pdf` · `Kenya-Standards/` (master §4.10) · `Certifications/Backend-Certifications.md` · [Playbook 2D](PLAYBOOK-2D-Web-Frontend-Development.md) (the frontend counterpart; shares the TypeScript lint base) |
| **Version** | 1.1, 2026-12-13 (1.1: remediation R16, decisions P-25 to P-29 and P-31: `--coverage --min` before other PHPUnit options plus a Clover floor check (§5.1.6); Sanctum token model through stored procedures (§5.1.5); empty view paths for an API with no views (§5.1.10); keyset paging in the procedure, no DRF paginator (§5.3.4); no `callproc()` in psycopg 3, reads as set-returning functions on PostgreSQL (§3.1, §5.3.3); Express 5.x as NestJS pins it, Node 26.15.0, TypeScript 6.0.x (§3.2)). 1.0, 2026-12-05 |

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

> **Local standards files** are cited by their path from the project root plus the **physical PDF page** (as `pdftotext -f N -l N` counts it), or the Markdown section heading, in the form confirmed by the user on 2026-12-04 (`HANDOVER.md` §6.2): `[Backend-Standards/Development/Django-Python/Django-Security/Django Deployment Checklist.pdf, p.1]`, `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/sanctum.md §"Token Expiration"]`. **Requirement IDs** such as `S3-SEC-12` are defined in `PLAYBOOK-3S-Web-Backend-Standards.md` §4. "P3 §n" means `PLAYBOOK-3-Web-Backend.md` section n; "S3 §n" means `PLAYBOOK-3S-Web-Backend-Standards.md` section n; "D2 §n" means `PLAYBOOK-2D-Web-Frontend-Development.md` section n.

**Must / shall** means required. **Should** means guideline: a departure needs a recorded decision (D-17 or D-18).

---

## Contents

1. [Purpose and scope](#1-purpose-and-scope)
2. [Order of authority](#2-order-of-authority)
3. [Choosing among the frameworks](#3-choosing-among-the-frameworks)
4. [Rules common to all frameworks](#4-rules-common-to-all-frameworks)
5. [Framework rules](#5-framework-rules)
6. [CI pipeline gates per framework](#6-ci-pipeline-gates-per-framework)
7. [Code review checklist](#7-code-review-checklist)
8. [Evidence the code must produce](#8-evidence-the-code-must-produce)
9. [Code-level Definition of Done](#9-code-level-definition-of-done)
10. [Common mistakes](#10-common-mistakes)
11. [References](#11-references)

---

## 1. Purpose and scope

This file turns the framework teams' own guidance, downloaded into `Backend-Standards/Development/`, into **rules for writing the code** of a government backend in the three stacks the user chose for category 3 (`HANDOVER.md` §3 item 2): **Laravel** (PHP), **Node.js** with **Express** or **NestJS** (TypeScript), and **Django** with **Django REST Framework** (Python). The rules that do not depend on the framework (repository, module header, naming, data access, errors, logging, secrets, dependencies, internationalisation, accessibility, hard-coding) are written **once**, in §4, and each framework section refers back to them.

**How it relates to the other three documents.** A backend team reads four documents, in this order, before any code is written (master playbook, "Reading order"):

| Order | Document | It answers | This file's relation to it |
|---|---|---|---|
| 1 | `ICTA-Systems-Applications-Playbook.md` | What the Kenyan government requires overall: the Standard, the 58 D-documents, ICTA companion documents, Kenyan law | Applies master §5 (Annex 9 coding rules), §6 (D-12 module header) and §7 (modern stacks) to PHP, TypeScript, Python and SQL |
| 2 | `PLAYBOOK-3-Web-Backend.md` | How a backend is delivered: Gate 0, reference architecture, the Annex 9 and stored-procedure position, database, API lifecycle, integration, hosting, security, privacy, testing, CI/CD, release | Implements P3 §4 (architecture), §5 (technology decision), §6 (database), §7 (API design), §9.3 (configuration), §10 (repository and headers), §11 (coding), §12 (security), §15 (observability), §16 (testing) and §17 (CI/CD) in code. It never relaxes them |
| 3 | `PLAYBOOK-3S-Web-Backend-Standards.md` | Which OWASP, NIST, IETF, OpenAPI, SLSA, CycloneDX and OpenTelemetry rules the product must meet, as requirement IDs `S3-<DOMAIN>-NN` | Each framework rule here cites the `S3-…` ID it meets, so every lint rule, configuration and test traces back to a requirement (S3 §6, "How the development playbook uses this file") |
| 4 | **This file** | How the code is written in each framework | — |

**In scope:** language and style, project structure and layering, data access (stored procedures through a repository, or the approved ORM deviation), calling the API contract and other systems, framework security in code (authentication of tokens, authorisation, validation, mass assignment, errors, headers, rate limits, secrets), tests, static analysis and lint configuration, performance budgets, accessibility of what the backend generates, build and release, upgrades, the CI gates, the review checklist and the evidence the code must produce.

**Out of scope:** what to build and when (P3), which external standard applies and at what level (S3), the browser tier (Playbook 2 and D2), the mobile client (Playbook 1 and D1), the identity provider product itself, and the people and certifications (P3 §24; `Certifications/Backend-Certifications.md`).

**The stored-procedure rule shapes every section.** Annex 9 says "Stored procedures/functions are required for all Database access (server side)" and that "SQL and .Net are the standard development platforms" (Std Annex 9, pp.141–142; P3 §5). None of the three stacks here is .NET, and all three ship or usually add an ORM (Eloquent, the Django ORM, and the ORMs Node teams usually add) whose normal use generates SQL. **This file therefore treats stored procedures behind a repository interface as the default in every framework (§4.4)**, and ORM-generated SQL as a D-18 deviation with the compensating controls P3 §5 lists (`S3-SEC-06`, `S3-ARC-13`).

**Other frameworks.** ASP.NET Core (the Annex 9 match, P3 §5), Spring Boot, FastAPI, Fastify and Go are allowed by P3 §5 but not covered here. A team that picks one writes its own equivalent of §5 for that framework, follows §4 and §6–§9 of this file unchanged (adapting the header and lint rules to the language), and records the choice in D-18 (§3.3).

---

## 2. Order of authority

When two sources disagree, follow this order, highest first. The higher source wins. A departure from any of them needs a decision record: **D-18** for coding-standards, platform and architecture deviations; **D-17** only where client-side logic is involved, which is usually "not applicable" for an API-only backend (P3 §22).

1. **The Standard and the ICTA documents:** ICTA.6.003:2023 (Annex 8 for integration, Annex 9 for code and the stored-procedure rule), InfoSec ICTA-3.003:2023, GIF, GEA, and the ICTA standards in `Kenya-Standards/ICTA/` that bind a backend (ERP Annex 3 and 4 for all government APIs, Cloud, Data Centre, Networks, the records standards, IT Governance, Human Capital).
2. **Kenyan law and regulator guidance** (master §4.10): DPA and its Regulations, CMCA, KICA and KICA-CP, ATI and ATI-R, the ODPC guidance notes and Data Sharing Code.
3. **The category playbook**, `PLAYBOOK-3-Web-Backend.md`, with its standards playbook `PLAYBOOK-3S-Web-Backend-Standards.md`.
4. **Platform-owner rules.** A backend has no app-store approval. The nearest equivalents are the Government Integration Platform (GIP) and the Government API Catalogue (GIF pp.63–64), the national identity provider, the payment gateway and shared registries, and the hosting provider's terms. S3 §5 turns them into a go-live checklist.
5. **Official framework guidance:** the Laravel 13.x docs, PHP-FIG (PSR-1, PSR-4, PER Coding Style), php.net, PHPStan and Larastan; nodejs.org, expressjs.com, docs.nestjs.com, TypeScript, ESLint, typescript-eslint and npm; docs.djangoproject.com, the DRF API guide, peps.python.org, Ruff, PyPA and pytest.
6. **Community style guides:** PHP The Right Way, Node Best Practices (goldbergyoni), the Google TypeScript and Python style guides and the Airbnb JavaScript style guide. `Backend-Standards/SOURCES.md` marks the Google guides and Node Best Practices as "widely adopted industry conventions, not framework rules".

**An international standard or a framework guide never overrides the Standard or Kenyan law.** It adds to them where it is stricter. Five examples of how the order works in this file:

| Conflict | Lower source says | Higher source says | Rule in this file |
|---|---|---|---|
| How the database is reached | Each framework's documentation centres on its ORM or query builder, which builds parameterised SQL: the query builder "uses PDO parameter binding" `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/queries.md §"Introduction"]`; Django querysets are "protected from SQL injection since their queries are constructed using query parameterization" `[Backend-Standards/Development/Django-Python/Django-Security/Django Security Overview.pdf, p.2]` | "Stored procedures/functions are required for all Database access" (Std Annex 9, p.141); the application's login has EXECUTE on procedures only (P3 §5, §6.4) | Stored procedures behind a repository interface are the **default** (§4.4). Using the ORM to generate SQL is a **D-18 deviation** with P3 §5's compensating controls. The ORM may still map procedure results and run migrations (§4.4) |
| API token lifetime | "By default, Sanctum tokens never expire" `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/sanctum.md §"Token Expiration"]` | Access tokens expire within 1 hour [ERP Annex 3 §3.2.1, p.38]; `S3-IAM-04`; master §4.10.4 item 2 | Sanctum's `expiration` **must** be set to 60 minutes or less, with expired tokens pruned daily; OAuth tokens from the government IdP are preferred (§5.1.5) |
| Default access policy | DRF's `DEFAULT_PERMISSION_CLASSES`, "if not specified, … defaults to allowing unrestricted access" `[Backend-Standards/Development/Django-Python/Django-REST-Framework/DRF Permissions.pdf, p.3]` | Deny by default; every function needs an explicit permission (`S3-SEC-12`; Std Annex 8, p.132, "no back-door access") | `DEFAULT_PERMISSION_CLASSES` is set to `IsAuthenticated` plus the project's deny-by-default policy class, and a test fails any view that declares no permission (§5.3.5) |
| Error detail in responses | Express's built-in handler writes the stack trace to the client and leaves it out only in the production environment `[Backend-Standards/Development/Nodejs/Express/Express Error Handling.pdf, p.4]`; NestJS returns `{message, error, statusCode}` bodies `[Backend-Standards/Development/Nodejs/NestJS/exception-filters.md §"Machine-readable error codes"]` | RFC 9457 Problem Details with the ICTA envelope members, and no technology details in any environment reachable by consumers (`S3-API-09`, `S3-SEC-21`; InfoSec 10.4.6; [ERP Annex 3 §3.5, p.42]) | Each stack registers **one** global error handler that renders Problem Details and never relies on an environment flag to hide stack traces (§4.5, §5.x.5) |
| Throttling defaults | DRF's example sets `'anon': '100/day'`, `'user': '1000/day'` `[Backend-Standards/Development/Django-Python/Django-REST-Framework/DRF Throttling.pdf, p.2]`; the NestJS example sets 10 requests per 60 s `[Backend-Standards/Development/Nodejs/NestJS/security-rate-limiting.md §"Rate Limiting"]` | 1,000 requests/min per API key, 100/min per user, 20% burst, at the gateway and in the service [ERP Annex 3 §3.2.4, p.39]; `S3-SEC-16` | The framework throttle is configured to the ICTA defaults (or stricter per route, for sign-in and OTP); the framework examples are not copied (§5.x.5) |

The same order is used in P3 §2 and S3 §2. Record any real conflict in the D-18 decision log.

---

## 3. Choosing among the frameworks

### 3.1 Decision table

Choose in the design phase together with the stored-procedure position (P3 Gate 0 item 0.10, §5), and record the outcome in an Architecture Decision Record attached to **D-18** (§3.3). Weigh the skills the **MCDA's own ICT staff** hold, not only the vendor's: the Standard requires in-house maintenance capability (Std 6.3.1.20, p.19; 6.3.1.34, p.25; 6.3.1.36, p.26).

| Factor | Laravel (PHP) | Node.js: NestJS (TypeScript) | Node.js: Express (TypeScript) | Django + DRF (Python) | ASP.NET Core, for comparison (not covered here) |
|---|---|---|---|---|---|
| **Team skills** | Large PHP pool in Kenya; many agency systems already run PHP. Batteries included: validation, policies, queues, scheduler, rate limiter, encryption, testing | TypeScript shared with the frontends (D2), so one language across tiers. Opinionated modules, dependency injection, guards, pipes and filters suit teams from Java or C# | Minimal and unopinionated: the team must choose and assemble validation, authorisation, logging and error handling itself. Suits small services and experienced Node teams | Strong where the MCDA already has Python data or analytics staff (category 7). Admin, ORM, migrations, forms and security middleware built in; DRF adds serializers, permissions, throttling and versioning | Fits an MCDA whose in-house staff are .NET developers (P3 §5) |
| **Platform reach** | Web APIs, queues (Horizon), scheduler, long-running workers (Octane) | APIs, microservices, queues, WebSockets, GraphQL | APIs and small services | APIs, admin back-office, data-heavy services | APIs, Windows and Linux hosting |
| **Annex 9 position** (Std pp.141–142) | **Departure.** Needs a D-18 deviation decision | **Departure.** Needs a D-18 deviation decision | **Departure.** Needs a D-18 deviation decision | **Departure.** Needs a D-18 deviation decision | **Matches the letter** of "SQL and .Net are the standard development platforms"; D-18 is not needed for the platform itself |
| **Stored-procedure fit** (§4.4) | Procedure calls through the database layer with bound parameters; Eloquent can hydrate models from procedure results | No built-in data layer: the team picks a driver (`pg`, `mssql`, `mysql2`) and calls procedures through a repository provider | Same as NestJS | parameterised `cursor.execute()` (psycopg 3 has no `callproc()`) behind a repository; the ORM is kept for migrations and admin only | Dapper or EF Core `FromSql` (P3 §5) |
| **Security defaults** | Strong: mass-assignment guard, CSRF for sessions, encrypted cookies, `FailOnUnknownFields`, policies, rate limiter, password hashing (§5.1.5) | Good once configured: `ValidationPipe` with `whitelist`, an authorisation guard that **denies a handler that declares no check** `[Backend-Standards/Development/Nodejs/NestJS/security-authorization.md §"Production checklist"]`, Helmet, throttler | **Weakest out of the box**: no validation and no authorisation layer, and the `X-Powered-By` header must be turned off by hand `[Backend-Standards/Development/Nodejs/Express/Express Security Best Practices.pdf, p.4]` | Strong: `SecurityMiddleware`, `check --deploy`, CSRF, password validators, host-header validation; but DRF's default permission is unrestricted (§2) | Strong server defaults |
| **Long-term support window** (checked 2026-12-05, §3.2) | 18 months of bug fixes and 2 years of security fixes per major; **no LTS releases** `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/releases.md §"Support Policy"]`. One major a year, so plan a major upgrade every year | Node.js LTS "typically guarantees that critical bugs will be fixed for a total of 30 months" `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Releases (LTS schedule).pdf, p.1]`. NestJS publishes **no formal support policy** (§3.2) | Node.js as for NestJS; Express publishes its own support timeline (§3.2) | 6.1: to December 2027. **6.2 LTS (April 2027) is supported to April 2030**; from Django 2028 every feature release gets three years `[Backend-Standards/Development/Django-Python/Django-Quality-and-Release/Django Download and Supported Versions.pdf, p.2]` | .NET LTS lines (`HANDOVER.md` §2.2) |
| **Licensing** | Laravel: MIT. PHP: PHP License. Free | NestJS, Node.js: MIT. Free | Express: MIT. Free | Django, DRF: BSD-3-Clause. Python: PSF License. Free | .NET: MIT. Free |
| **Kenyan hosting and data residency** | PHP-FPM behind Nginx, or containers, on GoK hosting (P3 §9.2; [CLOUD 6.5, p.12]). Managed Laravel hosting outside the GoK estate is not used for personal data unless the provider meets the Cloud Standard (`S3-PRV-12`) | Node containers on GoK hosting | Node containers on GoK hosting | Gunicorn or an ASGI server behind Nginx, or containers, on GoK hosting | IIS or Kestrel on GoK hosting |
| **Choose it when** | The MCDA's maintainers know PHP and the service is a conventional transactional API with queues and scheduled jobs | **Default Node choice.** The team shares TypeScript with a React, Vue or Angular frontend, or the backend is several services | A small, single-purpose service (webhook receiver, adapter) where NestJS is too heavy; or an existing Express codebase | The MCDA's maintainers know Python, or the backend is data-heavy (reporting, statistics, analytics feeds) | The MCDA's maintainers are .NET developers |

**Default recommendation.** For a new government backend that is **not** on .NET, choose the stack the MCDA's own staff can maintain (Std 6.3.1.34, p.25). Where skills are equal: **NestJS** where the frontend is TypeScript; **Laravel** for conventional transactional services; **Django** where the service is data-heavy or the MCDA's data team is Python. **Express should** be used only for small single-purpose services, because every control NestJS, Laravel and Django give by default must be added and evidenced by hand. A team that departs from this recommendation records the reason in the D-18 ADR.

### 3.2 Versions pinned (checked 2026-12-05)

| Component | Version pinned | Support window | Source checked | Change since 2026-12-03 |
|---|---|---|---|---|
| PHP | **8.5.x** (active support to 31 Dec 2027). **PHP 8.6.0 was released on 19 Nov 2026**, but Laravel 13 lists PHP **8.3–8.5** only, so 8.6 is not used until Laravel adds it | 8.5: security fixes to 31 Dec 2029 | `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/PHP Supported Versions.pdf, pp.2–3]`; `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/releases.md §"Support Policy"]`; [php.net supported versions](https://www.php.net/supported-versions.php) | **Yes:** PHP 8.6 released. PHP 8.4 leaves active support on 31 Dec 2026 |
| Laravel | **13.x** (released 17 Mar 2026). Bug fixes to Q3 2027, **security fixes to 17 Mar 2028**. Laravel 12 is security-only until 24 Feb 2027 | to 17 Mar 2028 | `Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/releases.md` §"Support Policy"; [Laravel releases](https://laravel.com/docs/13.x/releases) | None (`HANDOVER.md` §2.2 pinned 13.x) |
| Laravel Pint / PHPStan / Larastan | Pint (installed with Laravel); **PHPStan 2.x** (2.3.0 seen); **Larastan 3.x** (3.0+ for Laravel 11.16+) | Latest major only | `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/Larastan README.md §"Supported Laravel versions"]`; [PHPStan blog](https://phpstan.org/blog); [Larastan on Packagist](https://packagist.org/packages/larastan/larastan) | Larastan's exact latest 3.x patch was not confirmed on Packagist; pin from `composer.lock` |
| Pest / PHPUnit | **Pest 5.x** (requires PHP 8.4 and PHPUnit 13), or PHPUnit directly | — | [Pest 5 announcement](https://pestphp.com/docs/pest5-now-available) | **Yes:** Pest 5 has shipped; the local `Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/testing.md` covers both Pest and PHPUnit |
| Node.js | **26.x LTS** ("Lithium"; latest LTS **26.15.0**, the security release of 9 Dec 2026). Node 24 is in Maintenance LTS; Node 27 is in Alpha | about 30 months of LTS | `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Releases (LTS schedule).pdf, pp.1–2, 4]`; [Node.js releases](https://nodejs.org/en/about/previous-releases) | **Yes:** from Node 27 every major goes to LTS on an annual cycle (p.1); security release due 9 Dec 2026 |
| TypeScript, ESLint, typescript-eslint | **TypeScript 6.0.x** (6.0.3) until typescript-eslint accepts 7.x, then **7.0.x**; **ESLint 10.x** (10.16.0), **typescript-eslint 8.x**: the same pins as D2 §3.2, so frontend and backend share one lint base | — | D2 §3.2 (checked 2026-12-04; not re-checked on 2026-12-05) | If typescript-eslint's `peerDependencies` do not yet allow TypeScript 7 for typed linting, stay on 6.0.x and record it in D-18 (as D2 §3.2) |
| Express | **5.x as `@nestjs/platform-express` pins it** (5.3.0 on 2026-12-10; `npm view express version` and `@nestjs/platform-express` 12.6.3's dependency both 5.3.0, checked 2026-12-13) | See the Express support timeline | [expressjs.com](https://expressjs.com/); [Express 5.1 LTS timeline](https://expressjs.com/2025/03/31/v5-1-latest-release); [Express 5.2.1 release](https://newreleases.io/project/github/expressjs/express/release/v5.2.1) | The npm `latest` tag was not read directly: confirm with `npm view express version`. Do not start new work on Express 4 |
| NestJS | **12.x** (v12.0.0 released 27 Aug 2026: ESM-first core packages, Standard Schema validation; later 12.x minors added built-in security features). Secondary sources disagree on the latest patch (12.4.1 or 12.6.3, Nov 2026) | **No formal support policy** | [NestJS releases](https://github.com/nestjs/nest/releases); [InfoQ, NestJS 12](https://www.infoq.com/news/2026/10/nestjs-12-observability/); [endoflife.date/nestjs](https://endoflife.date/nestjs) | **Yes:** NestJS 12 is the current major; the local NestJS docs (downloaded 2026-12-03) are the v12 pages. Pin the exact patch from `npm view @nestjs/core version` at project start |
| Python | **3.14.x** (bugfix; end of life 2030-10). 3.15 (first released 2026-10-09) **may** be used once the pinned Django release lists it | to 2030-10 | `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/Python Versions and Support Status.pdf, pp.1–2]` | None |
| Django | **6.1.4** (released 2 Dec 2026 with 6.0.11 and 5.2.20, as a security release). 6.1 mainstream support to **April 2027**, extended to **December 2027**. **Plan the move to 6.2 LTS** (April 2027; supported to April 2030) | 6.1: to December 2027 | `[Backend-Standards/Development/Django-Python/Django-Quality-and-Release/Django Download and Supported Versions.pdf, pp.1–2]`; [Django downloads](https://www.djangoproject.com/download/); [6.1.4 release notes](https://docs.djangoproject.com/en/6.1/releases/6.1.4/) | **Yes:** 6.1.4 is new, and Django has announced a new policy: **from Django 2028 the version format is YYYY, a feature release every January, and every release gets three years** (p.2) |
| Django REST Framework | Latest 3.x that lists Django 6.1 as supported | Follows Django | `Backend-Standards/Development/Django-Python/Django-REST-Framework/` | Confirm DRF's supported Django range in its release notes before pinning |
| Ruff | **0.16.x** (0.16.4 seen, Aug 2026) as linter **and** formatter | Latest only | `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/Ruff Configuration.pdf, pp.2–3]`; [Ruff releases](https://github.com/astral-sh/ruff/releases) | Ruff releases often; pin from the lockfile |

Re-check every row at project start and every year (`S3-SEC-31`). A **minor or patch** upgrade inside the support window is a normal change (CR in D-08); a **major** one (Laravel 14, NestJS 13, Express 6, Django 6.2 or 2028, PHP 8.6, Node 28) is a planned change with a full regression run (§5.x.11). Security releases are applied within the remediation times in `S3-SEC-04` (critical ≤ 7 days, high ≤ 30 days).

### 3.3 Recording the decision

Every option covered here is a departure from Annex 9's ".Net" wording. Record:

1. **D-18 ADR "Backend stack"**: context (consumers, volumes, data classification, ASVS level from S3 §3.1, team skills), the options in §3.1, the decision and its consequences (support window and upgrade cadence from §3.2, hosting, the people who will maintain it). Cite **Course p.69** (free choice of language within interoperability and open standards) and **Course pp.8–9** (four-tier model, separation of business and data logic) as the rationale, as master §7 item 1 requires, and show in-house skills (Std 6.3.1.20, p.19; 6.3.1.36, p.26). The Head of ICT decides; Internal Audit/QA reviews.
2. **D-18 ADR "Data access"**: either "stored procedures for all data access, called through repositories (§4.4)", which keeps Annex 9; **or** a deviation to ORM-generated SQL with **all** of P3 §5's compensating controls: parameterised queries only, no dynamic SQL, least-privilege account per service, row-level security for multi-party data, DBA query review, and SAST rules for SQL injection (§6). The DBA signs this ADR.
3. **D-17**: "Not applicable: API-only backend" in the tracker (P3 §22), unless the backend also renders pages, in which case D2 applies to those pages.
4. The **versions pinned** from §3.2, with the date checked, and the planned upgrade dates (for Django, the 6.2 LTS move; for Laravel, the yearly major).

### 3.4 Gaps in the local sources

| Gap | Effect | How this file covers it |
|---|---|---|
| **No downloaded project configuration files** (no `phpstan.neon`, `pint.json`, `eslint.config.mjs` or `pyproject.toml`). The `Development/` folders hold the tools' documentation pages, which contain the configuration examples | Snippets cannot be copied from a ready-made config file | Every snippet in §5.x.7 starts from the example in the tool's own downloaded documentation (cited by file and page or section) and states what this file changes |
| **Laravel "Database: Getting Started" page** (raw SQL with `DB::select` and `DB::statement`) not downloaded; only `Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/queries.md` (query builder) is local | Calling stored procedures in Laravel cannot be cited from a local file | The pattern in §5.1.3 is marked industry practice; it uses only bound parameters, as `queries.md` and the OWASP Laravel cheat sheet require |
| **Django "Performing raw SQL queries" page** not downloaded | Same for Django | §5.3.3 cites the "Use raw SQL" section of the Database Access Optimization page `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Database Access Optimization.pdf, p.2]` and marks the `callproc` pattern industry practice |
| **No OpenTelemetry SDK guides** for PHP, Node or Python | Tracing setup cannot be cited per language | The rule (`S3-OPS-08`) comes from S3; SDK setup is industry practice; see [opentelemetry.io](https://opentelemetry.io/docs/languages/) |
| **No mypy or pyright page** (Python type checking) | The Python type-check gate cannot be cited | PEP 484 is local `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/PEP 484 Type Hints.pdf]`; the checker (mypy with django-stubs) is industry practice |
| **No Express support policy page, and NestJS publishes none** | Support windows rest on web pages and secondary sources (§3.2) | Re-check at each project start; treat "no published policy" as a risk in the D-18 ADR |
| The OWASP Django REST Framework cheat sheet still uses the **API Security Top 10 2019** numbering `[Backend-Standards/Development/Django-Python/Django-Security/OWASP Django REST Framework Cheat Sheet.md §"OWASP API Security Top 10 (2019)"]` | Its risk numbers differ from S3, which uses the 2023 edition | Use its DRF advice, but map risks with S3's 2023 IDs (API1–API10) |

---

## 4. Rules common to all frameworks

These rules apply whichever stack is chosen. Each framework section (§5) shows how its tools enforce them.

### 4.1 Repository layout and branching

One repository per deployable service (or one monorepo with one folder per service), owned by the MCDA, with access on business need and every access audited (InfoSec 11.2; P3 §10). The layout below is the same in every stack, so reviewers, the DBA and auditors find things in the same place:

```
<service>/
├── api/                    # OpenAPI 3.1 (and AsyncAPI 3.0) contract: written before the code (S3-API-01)
│   ├── openapi.yaml
│   └── spectral.yaml       # GoK API style ruleset (S3 §7 gap; S3-API-02)
├── src/ | app/ | <project>/  # the framework's own layout (§5.x.2)
├── db/
│   ├── templates/          # SQL templates for insert, update, delete, select (Std Annex 9, p.142; P3 §6.3)
│   ├── procedures/         # one file per stored procedure, with the D-12 header
│   ├── functions/          # DBA-owned (CODEOWNERS)
│   ├── triggers/           # DBA-owned (CODEOWNERS)
│   ├── migrations/         # versioned, reviewed SQL (P3 §6.2)
│   └── tests/              # tSQLt or pgTAP (D-15)
├── tests/                  # unit, integration, contract, API tests (§4.11)
├── docs/adr/               # D-18 ADRs; runbooks (D-42) link here
├── .github/ or .gitlab/    # pipeline as code, reviewed like code (S3-SSC-03)
├── CODEOWNERS
├── CHANGELOG.md            # Std 6.3.1.31(g), p.25
└── <lockfile>              # composer.lock | package-lock.json | uv.lock / requirements.txt with hashes
```

| Rule | Source |
|---|---|
| **Trunk-based development**: short-lived branches; `main` protected; history cannot be rewritten on protected branches (**SLSA Source L2**); required reviews and checks enforced by the platform **should** be on (**Source L3**) | P3 §10; `S3-SSC-05` |
| Every change reviewed by someone other than the author; SAST, secret scanning and the header check run on the pull request | `S3-SSC-06`; Std Annex 9, p.142 (walkthrough) |
| **Conventional Commits** carrying the change ID: `fix(api): reject expired permits [CR-0052]` | P3 §10 |
| **SemVer** for the service and, separately, for the API contract (`info.version`) | P3 §10; `S3-API-13` |
| **CODEOWNERS**: the DBA for `db/functions/**`, `db/triggers/**` and `db/migrations/**`; Team Leads for shared libraries and middleware; the Security lead for authentication, authorisation and gateway configuration | Std Annex 9, p.141; P3 §5, §10 |
| No production credentials, data or `.env` files in the repository; program source is not held on operational systems | InfoSec 11.2.1; `S3-SEC-27` |

### 4.2 The D-12 module header

Every source module (class, controller, service, command, job, migration, stored procedure, function and trigger) carries the master §6 header. Fields 1–11 are required by the Standard; 12–19 are recommended (master §6). Annex 9 also asks for inline comments on variables at declaration and comment blocks on complex logic (master §5). SQL modules use the template in P3 §6.3 unchanged.

**Where the header goes.** In PHP, as the file-level DocBlock directly after the opening `<?php` tag and before `declare(strict_types=1);`, which is the block order the PER Coding Style example shows `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/PER Coding Style (successor to PSR-12).pdf, p.9]`. In TypeScript, as the first comment in the file. In Python, as the module docstring, which PEP 257 says should list what the module exports `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/PEP 257 Docstring Conventions.pdf, pp.2, 4]`.

**Laravel (PHP) example**

```php
<?php

/**
 * Module name   : ApprovePermitAction
 * Purpose       : Apply approval rules to a permit application.
 * Description   : Checks the officer's jurisdiction (BR-012) and the status transition (BR-021)
 *                 through PermitPolicy, then calls core.usp_Application_UpdateStatus via
 *                 PermitRepository. Publishes PermitApproved through the outbox.
 *                 Errors: PERMIT_INVALID_TRANSITION (409), PERMIT_CONFLICT (412).
 * Original author : <name or account>
 * Original implementation date : yyyy-mm-dd
 * Design ref    : D-05 SVC-07, PRC-031      Requirements : REQ-061..REQ-064
 * Unit tests    : tests/Unit/ApprovePermitActionTest.php (UT-301..UT-312)
 * Hard-coding approval : none
 * Security notes: S3-SEC-11 (object check), S3-SEC-15 (maker-checker)
 * Sample execute: app(ApprovePermitAction::class)->handle($officer, permitId: 1042, rowVersion: 'AAAAAAAAB9E=');
 *
 * CHANGE CONTROL LIST
 * Date       | Author | Change ID | Reason            | Description
 * yyyy-mm-dd | <name> | CR-0045   | Rejection reasons | Added $reasonCode; audit row includes reason
 */

declare(strict_types=1);

namespace App\Actions\Permits;
```

**Node.js (TypeScript, NestJS or Express) example**

```ts
/**
 * Module name   : PermitApprovalService
 * Purpose       : Apply approval rules to a permit application.
 * Description   : Checks jurisdiction (BR-012) and transition (BR-021); calls
 *                 core.usp_Application_UpdateStatus through PermitRepository with the
 *                 caller's session id and correlation id; writes the outbox row in the same
 *                 transaction. Errors: PERMIT_INVALID_TRANSITION (409), PERMIT_CONFLICT (412).
 * Original author : <name or account>
 * Original implementation date : yyyy-mm-dd
 * Design ref    : D-05 SVC-07, PRC-031      Requirements : REQ-061..REQ-064
 * Unit tests    : src/permits/permit-approval.service.spec.ts (UT-301..UT-312)
 * Hard-coding approval : none
 * Security notes: S3-SEC-11, S3-SEC-15
 * Sample execute: await service.decide({ permitId: 1042, approve: true, rowVersion: 'AAAAAAAAB9E=' }, principal);
 *
 * CHANGE CONTROL LIST
 * Date       | Author | Change ID | Reason            | Description
 * yyyy-mm-dd | <name> | CR-0045   | Rejection reasons | Added reasonCode; audit row includes reason
 */
```

**Django (Python) example**

```python
"""
Module name   : permits.services.approval
Purpose       : Apply approval rules to a permit application.
Description   : Checks jurisdiction (BR-012) and transition (BR-021) with PermitPolicy,
                calls core.usp_Application_UpdateStatus through PermitRepository inside
                transaction.atomic(); queues PermitApproved with transaction.on_commit().
                Errors: PERMIT_INVALID_TRANSITION (409), PERMIT_CONFLICT (412).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SVC-07, PRC-031      Requirements : REQ-061..REQ-064
Unit tests    : permits/tests/test_approval.py (UT-301..UT-312)
Hard-coding approval : none
Security notes: S3-SEC-11, S3-SEC-15
Sample execute: approve_permit(principal, permit_id=1042, row_version="AAAAAAAAB9E=")

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason            | Description
yyyy-mm-dd | <name> | CR-0045   | Rejection reasons | Added reason_code; audit row includes reason
"""
```

**Enforcement.** A pipeline step (P3 §17 step 2) fails the build if a changed source or SQL file lacks any of fields 1–11 (`Module name`, `Purpose`, `Description`, `Original author`, `Original implementation date`, `Sample execute`, `CHANGE CONTROL LIST`), or if the change list has no line with the pull request's change ID. The check is a short script kept in the repository (industry practice); its output is D-12 evidence (§8).

**Module size.** Annex 9's "4 page rule of thumb" (Std p.147) is applied as P3 §10 sets it: about **250 lines per class and 40 per function**, enforced by the analysers in §5.x.7 (ESLint `max-lines` and `max-lines-per-function`; Ruff's complexity and statement-count rules; for PHP, a size check in the pipeline). These thresholds trigger a review, not an automatic split: the Annex 9 checklist asks you to weigh the data passed between routines, temporary tables and extra database calls first (Std p.147).

### 4.3 Naming

| Item | Rule | Source |
|---|---|---|
| Language | All identifiers, comments, log and system messages, database names and error codes in **English**; only user-facing text is localised (§4.8) | [ERP 6.1.2.6(f), p.17]; P3 §11 rule 12 |
| PHP | Classes `StudlyCaps`, methods `camelCase`, one class per file, namespace matches the path (PSR-4) | `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/PSR-1 Basic Coding Standard.pdf, p.1]`; `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/PSR-4 Autoloader.pdf, p.1]` |
| TypeScript | `UpperCamelCase` for classes, interfaces, types and enums; `lowerCamelCase` for variables, functions, methods and properties; file names `kebab-case` (NestJS convention: `permit-approval.service.ts`) | `[Backend-Standards/Development/Nodejs/TypeScript-Lint-and-Dependencies/Language-and-Style/Google TypeScript Style Guide.pdf, pp.52–53]` |
| Python | Classes `CapWords`; functions, methods and variables `lower_case_with_underscores`; modules short and lower case | `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/PEP 8 Style Guide for Python Code.pdf, pp.19–20]` |
| Database | As D-12 and P3 §6.1: `snake_case` tables in PostgreSQL or `PascalCase` in SQL Server; procedures `usp_<Entity>_<Action>`; audit columns `created_at`, `created_by`, `updated_at`, `updated_by`, row version | P3 §6.1; Std p.142 |
| HTTP | Lower-case kebab-case paths, plural nouns, major version in the path: `/api/v1/permit-applications/{id}` | P3 §7.2; `S3-API-08`, `S3-API-13` |
| Error codes | Upper snake case from the error catalogue (`VALIDATION_ERROR`, `ACCESS_DENIED`, plus service codes such as `PERMIT_INVALID_TRANSITION`); never re-used for a different meaning | [ERP Annex 3 §3.5, p.42]; `S3-API-09` |
| Configuration keys | Upper snake case environment variables, prefixed by service (`PERMITS_DB_HOST`); never a secret value in a default | `S3-ARC-12` |

### 4.4 Data access: stored procedures behind a repository

This is the default in all three stacks (P3 §4.1 "Reconciling the two", §5; `S3-SEC-06`, `S3-ARC-13`):

1. **Business rules live in the application tier** (services, actions, policies). **Data access lives in stored procedures**, called through a **repository interface** (`PermitRepository`), so the domain layer does not depend on the database type (Course pp.8–9).
2. The repository calls each procedure with **typed, bound parameters only**: never by concatenating input into SQL, in the application or inside the procedure (`S3-SEC-06`).
3. Every call passes **session information**: `SessionUserId`, `CorrelationId`, and `BatchRunId` for batch runs (Std Annex 9, p.141; P3 §5). Drop-down procedures for non-sensitive lists may omit the session user (Std Annex 9, p.141).
4. The service's **database login has EXECUTE on its own procedures only**, no table rights (P3 §5, §6.4; `S3-SEC-23`). A migration login, used only by the pipeline, owns schema changes.
5. **Optimistic concurrency**: each update takes the row version read earlier; zero rows affected becomes a `412` (`S3-API-11`).
6. One **transaction** per business operation; the outbox row (P3 §4.2) is written in the same transaction; side effects (events, e-mails) run only after commit.
7. **Migrations** are written as reviewed SQL (P3 §6.2) and run by the pipeline. A framework migration tool **may** be used if it emits SQL that the DBA reviews; expand → migrate → contract for production.
8. **ORM use**: the ORM **may** hydrate objects from procedure result sets, and **may** be used in tests to arrange data. Using it to generate queries against application tables is the **D-18 deviation** in §3.3 item 2; when approved, only the ORM's parameterised API is used, raw-SQL helpers take bindings only, and every query sits behind the same repository interface so it can later move into a procedure.

### 4.5 Error handling and logging

**Errors.** Each service has **one error catalogue** (Std p.146; P3 §11 rule 4) and **one global error handler** that turns every exception into an **RFC 9457 Problem Details** response with the ICTA members (`S3-API-09`; [ERP Annex 3 §3.5, p.42]):

```json
{
  "type": "https://api.example.go.ke/problems/permit-invalid-transition",
  "title": "The permit cannot move to the requested status.",
  "status": 409,
  "code": "PERMIT_INVALID_TRANSITION",
  "details": [{ "field": "status", "issue": "transition_not_allowed", "value": "APPROVED" }],
  "requestId": "c7b1f0e2-…",
  "timestamp": "2026-12-05T09:14:03+03:00"
}
```

- Domain errors map to 4xx with their catalogue code; validation errors to `400` or `422` with `details[]`; unexpected errors to `500` with `code: SERVER_ERROR`, the `requestId`, and **no** stack trace, SQL, class names or library versions (`S3-SEC-21`; InfoSec 10.4.6).
- **Fail closed:** if an authorisation check, token validation or a security dependency fails, the request is refused, never allowed (`S3-SEC-21`).
- Retries on outbound calls follow Annex 8: retry *x* times, return an error the caller can show, and alert the support team (Std Annex 8, p.132; `S3-OPS-13`).

**Logs.** Structured JSON to standard output, collected by the platform (`S3-OPS-02`):

| Rule | Source |
|---|---|
| Every request log line has the ICTA fields: request ID, ISO 8601 UTC timestamp, client IP or key, user ID, endpoint and method, request and response sizes, duration, status; plus the W3C trace ID | [ERP Annex 3 §3.4.1, p.41]; `S3-OPS-02`, `S3-OPS-08` |
| Security events (sign-in success and failure, authorisation denials, validation failures, rate-limit hits, security-control failures) are logged with a fixed vocabulary | `S3-OPS-03` |
| **No personal data, secrets, tokens or passwords** in logs: redact by key name in the logger, never interpolate values into message strings | InfoSec 11.14.10.1; `S3-OPS-04`; P3 §13.8 |
| CR, LF and control characters in logged values are encoded (log injection) | `S3-OPS-05` |
| Business audit records (who, what, when, before and after) are written by the stored procedures into the append-only audit tables, not by application logs | P3 §6.4; `S3-OPS-06`, `S3-PRV-11` |
| Times are stored and logged in UTC; converted to Africa/Nairobi only at the edges | P3 §11 rule 7; InfoSec 11.14.13 |

### 4.6 Secrets

- Secrets (database credentials, API keys, signing keys, client secrets, encryption keys) come **only** from the secrets manager or HSM at runtime, with least-privilege access, audit, expiry and automated rotation (`S3-SEC-27`; P3 §9.3). API keys are rotated at least quarterly [ERP Annex 3 §3.2.1, p.38].
- No secret in code, images, `.env` files in the repository, CI variables printed to logs, or test fixtures. Laravel's own guidance says the `.env` file "should not be committed to your application's source control" `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/configuration.md §"Environment File Security"]`.
- The application **fails to start** if a required secret or setting is missing or malformed (schema-validated configuration, §5.x.2).
- The pipeline's own secrets are short-lived and least-privilege, workload identity preferred (`S3-SSC-13`).
- Secret scanning runs on every pull request and on build logs (`S3-SEC-27`; §6).

### 4.7 Dependency policy and SBOM

| Rule | Laravel | Node.js | Django | Source |
|---|---|---|---|---|
| Lockfile committed; CI installs **only** from it | `composer.lock`; `composer install --no-dev --prefer-dist` | `package-lock.json`; **`npm ci`**, which fails if the lockfile and `package.json` disagree `[Backend-Standards/Development/Nodejs/TypeScript-Lint-and-Dependencies/Dependencies/npm ci (reproducible installs).pdf, p.1]` | Hashed requirements (`pip install --require-hashes`) or `uv.lock` | `S3-SSC-11` |
| Install scripts | Review Composer plugins (`allow-plugins` list) | **`--ignore-scripts`** in CI, with an allow-list for packages that need build scripts `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Security Best Practices.pdf, p.6]`; `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP NPM Security Cheat Sheet.md §"3) Minimize attack surfaces by ignoring run-scripts"]` | Prefer wheels; no `setup.py` execution from unknown sources | `S3-SSC-11` |
| Known vulnerabilities | `composer audit` | `npm audit --audit-level=high` `[Backend-Standards/Development/Nodejs/TypeScript-Lint-and-Dependencies/Dependencies/npm audit.pdf, p.7]` and `npm audit signatures` (p.2) | `pip-audit` | `S3-SEC-04`; `S3-SSC-11` |
| Registry | Packagist through an MCDA proxy | npm through an MCDA proxy `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP NPM Security Cheat Sheet.md §"Use a local npm proxy"]` | PyPI through an MCDA proxy | `S3-SSC-11` |
| SBOM (CycloneDX, from the built artefact) | CycloneDX PHP Composer plugin | `@cyclonedx/cyclonedx-npm` | `cyclonedx-py` | `S3-SSC-10`; P3 §17 step 6 |

Further rules: a new direct dependency needs a reason in the pull request (maintenance, licence, size) and the Team Lead's approval; **licences** are checked against the MCDA's allow-list and recorded in D-49 (the SBOM doubles as the open-source inventory, [ERP 6.1.2.4, pp.14–15]); typosquatting is checked by reading the exact package name before adding it `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP NPM Security Cheat Sheet.md §"10) Understanding typosquatting and slopsquatting attacks"]`; runtimes and frameworks stay on supported versions (`S3-SSC-12`; §3.2). The SBOM tool names are industry practice; the CycloneDX format is S3's format of record.

### 4.8 Internationalisation (English and Kiswahili)

- Code, logs and error **codes** are English (§4.3). Error **titles and details** that a person may read (a citizen through a mobile app, an officer through a portal) are translatable, with **English and Kiswahili** catalogues at minimum.
- The service picks the language from `Accept-Language` (`en`, `sw`), falls back to English, and returns `Content-Language`. Django supports this directly: translation follows the `Accept-Language` header `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Internationalization.pdf, p.1]`; Laravel uses `lang/en` and `lang/sw` files; NestJS and Express use a message catalogue library (industry practice).
- Clients **should** key their own text on `code`, not on `title`, so a translation change never breaks a client.
- Dates, times and money in payloads are not localised: ISO 8601 with offset, integer minor units or decimal strings with `KES` (`S3-API-06`). Localisation happens in the client.
- SMS and e-mail templates sent by the backend are kept per language and reviewed by a Kiswahili speaker before release (industry practice).

### 4.9 Accessibility (WCAG 2.2 AA and KS 2952)

A backend has no screens, but it **produces** things people read:

| Output | Rule | Source |
|---|---|---|
| Generated documents (certificates, receipts, permits, reports) | Tagged, accessible PDF (structure tags, reading order, language, alternative text for images, real text not images of text) | [KS2952 11, pp.48–60]; P3 §13.6 |
| HTML e-mails | Semantic HTML, alt text, sufficient contrast, readable without images; WCAG 2.2 AA where it applies | Industry practice (WCAG 2.2 AA is the kit's web baseline, P2 and S2) |
| SMS and USSD text | Plain language, no information carried only by formatting; English and Kiswahili | Industry practice |
| Developer portal and API documentation | **Should** meet KS 2952 where it is a web portal | `S3-API-19` |
| Error messages | Specific, actionable text in `title`/`detail` so clients can show an accessible error (`details[].field` names the field) | `S3-API-09`; P3 §7.2 |
| Complaints and rights channels | Accessible to persons with disabilities | [KICA-CP r.8, p.5]; P3 §13.3 |

### 4.10 Hard-coding approvals (D-14)

- No hard-coded credentials, URLs, thresholds, fees, status lists, role names or tax rates: use configuration (environment or config service) or **reference tables** (P3 §11 rule 5; `S3-ARC-12`). Status transitions live in a reference table, not in an `if` chain (P3 §6.3 example).
- Where a constant cannot be avoided (a protocol value, a legal constant), it goes into the **D-14 register** with the BSA's written approval (Std p.142; master §5), and the code carries the register reference next to it:

```php
private const MAX_UPLOAD_BYTES = 10_485_760; // D-14: HC-007 (10 MiB upload ceiling, approved yyyy-mm-dd)
```

- Reviewers reject unexplained literals in business logic; the lint rules for "magic numbers" (§5.x.7) help find them. Constants in SQL (status codes, limits) are in D-14 too (P3 §22).

### 4.11 Shared testing rules

| Level | Rule | Target | Source |
|---|---|---|---|
| Unit | Domain logic, validators, mappers, policies; no network or database | **≥ 80% of domain logic** (line coverage gate on the domain and application layers) | P3 §16; D-15 |
| Database unit | Every stored procedure: valid, invalid, boundary, concurrency, audit row written; **tSQLt** or **pgTAP** in a container | Every procedure | P3 §6.3, §16; D-15 |
| Integration | Service against a real database and broker in containers (Testcontainers) | Every repository and adapter | P3 §16; D-11, D-26 |
| Contract | Provider verification of every consumer's Pact; OpenAPI lint and `oasdiff` breaking-change check | Every consumer | P3 §16, §17 step 4; `S3-API-02` |
| API and security | Every endpoint and error case from the OpenAPI; **role-switching** and cross-tenant tests for every endpoint; token tests (forged, expired, wrong audience, `alg=none`); mass-assignment and extra-field tests | Every endpoint | Std p.147; `S3-SEC-11`–`-13`; `S3-IAM-02`; D-24 |
| Logging | A test that a security event writes the expected log line, and that a known personal-data field is redacted | Each security event type | `S3-OPS-03`, `S3-OPS-04` |

Every test name or docstring carries its **test ID** (`UT-301`) so D-15 and D-24 can list it; tests are repeatable and need no manual set-up (Std p.147 checklist: "unit tests are documented and repeatable").

### 4.12 Shared security baseline for every backend

These rules apply in every framework; §5.x.5 shows each framework's mechanism.

| # | Rule | Meets |
|---|---|---|
| B-1 | **Token validation** on every request with a maintained library: signature against the IdP's JWKS, algorithm allow-list, `iss`, `aud`, `exp`, `nbf`, `typ` (`at+jwt`) where offered; never decode without verifying | `S3-IAM-02`, `S3-IAM-03` |
| B-2 | **Deny by default**: a route with no declared permission fails a test and is refused at runtime | `S3-SEC-12` |
| B-3 | **Object-level checks** in the service after loading the record, and `SessionUserId` passed to the procedure | `S3-SEC-11` |
| B-4 | **Explicit request and response models**: allow-listed input fields, unknown fields rejected on writes; output through resources, serializers or DTOs, never raw entities | `S3-SEC-13`, `S3-API-07` |
| B-5 | **Input validated** in the service against the contract schema and business rules, even when the gateway validates | `S3-SEC-07` |
| B-6 | **Limits**: body size, upload size, page size, query timeout, per-user and per-key rate limits | `S3-SEC-16`, `S3-API-16` |
| B-7 | **Outbound calls**: allow-listed hosts, TLS verification on, connect and read timeouts, retries with back-off for idempotent calls only, circuit breaker; responses validated like input | `S3-SEC-18`, `S3-SEC-19`, `S3-OPS-13` |
| B-8 | **Response headers**: `Content-Type` always set; `Cache-Control: no-store` on personal data; `X-Content-Type-Options: nosniff`; HSTS at the edge; no framework or version banner | `S3-API-17`, `S3-SEC-20` |
| B-9 | **CORS** off for system-to-system APIs; where a browser client exists, an explicit origin allow-list, never `*` with credentials | `S3-SEC-20`; P3 §12.2 (API8) |
| B-10 | **Health and metrics** endpoints exist but are not exposed through the public gateway | `S3-API-18` |
| B-11 | **Debug off** in every shared environment; no sample routes, no directory listings | `S3-SEC-20` |
| B-12 | **Uploads**: size and count limits, content-type checks by content, generated names outside the web root, malware scan before processing | `S3-SEC-09` |
| B-13 | **Cryptography** from the framework or platform library only (no custom crypto); random values from a CSPRNG | `S3-SEC-24`, `S3-SEC-29` |
| B-14 | **No local password store** unless D-18 approves it; then Argon2id (or the framework's strongest supported hasher) at the cheat sheet's work factors | `S3-SEC-28`, `S3-IAM-13` |
| B-15 | **Idempotency** keys on create and payment POSTs, stored with the response | `S3-API-10` |

---

## 5. Framework rules

Each framework has the same eleven subsections. "L-" (Laravel), "N-" (Node.js) and "D-" (Django) prefixes are not used for rules; the subsection number is the reference (for example §5.1.5 is Laravel security). Every rule that meets a standards-playbook requirement names its `S3-…` ID.

### 5.1 Laravel (PHP)

Local sources: `Backend-Standards/Development/Laravel-PHP/` (Laravel 13.x Markdown docs; PSR-1, PSR-4, PSR-12, PER Coding Style, PHP The Right Way, PHPStan rule levels and the Larastan README as PDFs or Markdown; the OWASP Laravel and PHP Configuration cheat sheets).

#### 5.1.1 Language and style rules

| Rule | Source |
|---|---|
| **PHP 8.5**, `declare(strict_types=1);` in every file; typed properties, parameters and return types everywhere; `readonly` value objects for commands and results; enums for closed sets that are not reference data | §3.2; `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/PER Coding Style (successor to PSR-12).pdf, p.9]` |
| Code style is **PER Coding Style** (PHP-FIG's maintained successor to PSR-12) through **Laravel Pint**; the `laravel` preset is allowed because it builds on the same rules. Pint runs in check mode in CI; it never commits to the branch | `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/pint.md §"Presets"]`; `Backend-Standards/SOURCES.md` (PER "used by Laravel Pint") |
| PSR-1 and PSR-4: one class per file, `StudlyCaps` classes, `camelCase` methods, namespace = path | `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/PSR-1 Basic Coding Standard.pdf, p.1]`; `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/PSR-4 Autoloader.pdf, p.1]` |
| No facades or global helpers inside the domain layer: inject interfaces through the service container (constructor injection), so domain code is testable without Laravel | `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/container.md §"Binding Interfaces to Implementations"]` |
| No `dd()`, `dump()`, `var_dump()` or `ray()` left in code; no `@` error suppression; no `eval`, `exec`, `shell_exec`, `system` or `passthru` on input (`S3-SEC-08`) | `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/OWASP Laravel Cheat Sheet.md §"Command Injection"]` |

#### 5.1.2 Project structure and architecture

Keep Laravel's standard layout `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/structure.md §"The App Directory"]` and add the layers P3 §4 requires:

```
app/
├── Http/
│   ├── Controllers/Api/V1/     # thin: authorize → FormRequest → Action → Resource
│   ├── Requests/               # FormRequest per write operation (validation + authorize())
│   ├── Resources/              # JsonResource per response shape (S3-SEC-13)
│   └── Middleware/             # correlation id, Problem Details, security headers
├── Actions/ (or Services/)     # application layer: one use case per class
├── Domain/                     # entities, value objects, domain errors (no Laravel imports)
├── Repositories/
│   ├── Contracts/PermitRepository.php
│   └── Sql/SqlPermitRepository.php   # calls stored procedures (§5.1.3)
├── Policies/                   # one policy per resource (S3-SEC-11, -12)
├── Jobs/  Listeners/  Console/ # queued and scheduled work (BatchRunId)
└── Providers/                  # container bindings, strictness, rate limiters
config/                         # reads env() only here; code reads config() (cache-safe)
routes/api.php                  # /api/v1/..., every route behind auth + throttle
database/migrations/            # only if the D-18 data-access ADR allows; else db/migrations/*.sql
```

- **Controllers are thin**: authorise, validate through a FormRequest, call one Action, return a Resource. No queries or business rules in controllers.
- **Configuration** is read with `env()` only inside `config/*.php`; application code uses `config()`, so `php artisan optimize` (which caches configuration) works in production `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/deployment.md §"Optimization"]`.
- **Required settings are validated at boot** (a service provider that throws if `DB_*`, IdP issuer or JWKS URL are missing), so a bad deployment fails fast (§4.6).
- **Queues and scheduler**: jobs carry the correlation ID and, for batch work, a `BatchRunId` registered in `batch_run` (P3 §5); scheduled tasks that must not overlap use `withoutOverlapping()` `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/scheduling.md §"Preventing Task Overlaps"]`.

#### 5.1.3 State and data

- **Default: stored procedures through the repository** (§4.4). The repository calls a procedure with bound parameters only and passes session information (industry practice; the Laravel raw-SQL page was not downloaded, §3.4):

```php
final class SqlPermitRepository implements PermitRepository
{
    public function __construct(private readonly ConnectionInterface $db) {}

    public function updateStatus(int $permitId, PermitStatus $status, string $rowVersion, SessionContext $ctx): void
    {
        // Bound parameters only: never concatenate input (S3-SEC-06; Std Annex 9, p.141)
        $rows = $this->db->select(
            'EXEC core.usp_Application_UpdateStatus @ApplicationId = ?, @NewStatus = ?, @RowVersion = ?, @SessionUserId = ?, @CorrelationId = ?, @BatchRunId = ?',
            [$permitId, $status->value, base64_decode($rowVersion), $ctx->userId, $ctx->correlationId, $ctx->batchRunId],
        );
        // On PostgreSQL: 'CALL core.usp_application_update_status(?, ?, ?, ?, ?, ?)'
        if ($rows === [] ) {
            throw new ConcurrencyConflict($permitId); // → 412 (S3-API-11)
        }
    }
}
```

- **Raw SQL fragments always use bindings.** Laravel's `whereRaw`, `selectRaw` and friends accept a bindings array; the OWASP cheat sheet shows `whereRaw('email = "'.$request->input('email').'"')` as the vulnerable form and `whereRaw('email = ?', [$request->input('email')])` as the fix `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/OWASP Laravel Cheat Sheet.md §"Raw Query SQL Injection"]`. Column names never come from input `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/OWASP Laravel Cheat Sheet.md §"Column Name SQL Injection"]`; nor do validation-rule table or column names (§"Validation Rule SQL Injection"). (`S3-SEC-06`)
- **If the D-18 ORM deviation is approved**: Eloquent models keep `$fillable` allow-lists, never `$guarded = []` or `Model::unguard()`, and never `forceFill`/`forceCreate` on unvalidated input `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/OWASP Laravel Cheat Sheet.md §"Mass Assignment"]`. Strictness is switched on outside production: `Model::preventLazyLoading()` (N+1 queries) and `Model::preventSilentlyDiscardingAttributes()` `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/eloquent.md §"Configuring Eloquent Strictness"]`. (`S3-SEC-13`)
- **Transactions**: one `DB::transaction()` per Action; the outbox row is written inside it; events and mail are dispatched after commit (queued listeners after commit `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/events.md §"Queued Event Listeners and Database Transactions"]`).
- **Cache** holds only non-personal reference data, or per-user data with keys that include the user ID; nothing personal in a shared cache without encryption (`S3-PRV-03`). Atomic locks protect one-at-a-time operations `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/cache.md §"Atomic Locks"]`.
- **Queued jobs that carry personal data implement `ShouldBeEncrypted`**, so the payload is encrypted on the queue `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/queues.md §"Encrypted Jobs"]`. (`S3-PRV-03`)

#### 5.1.4 Calling the backend contract

For a backend, "the contract" is the OpenAPI it **publishes** and the APIs it **consumes**.

- **Publishing.** Routes and payloads follow `api/openapi.yaml`, written first (`S3-API-01`). Responses are built with **API Resources** (one per response shape), never by returning a model `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/eloquent-resources.md §"Concept Overview"]`. Pagination is cursor-based with a maximum page size (`S3-API-16`). Errors go through one exception renderer that returns Problem Details (§5.1.5). A contract test (Schemathesis against the running app in CI) proves the code matches the file (§6).
- **Consuming.** Outbound calls use the **HTTP client** with explicit `timeout()` and `connectTimeout()` (the defaults are 30 s and 10 s, too long for most government APIs) and `retry()` only on idempotent calls `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/http-client.md §"Timeout"]`; §"Retries". Every response is validated (status, schema) before use (`S3-SEC-19`). Base URLs come from configuration and are checked against an allow-list (`S3-SEC-18`). Authentication to other systems uses client credentials with mTLS or private-key JWT from the secrets manager (`S3-IAM-07`).
- In tests, `Http::preventStrayRequests()` makes any unfaked outbound call fail `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/http-client.md §"Preventing Stray Requests"]`.
- Each request's correlation ID is put in Laravel's `Context`, so it is added to every log line and carried into queued jobs; values that must not be logged go in **hidden** context `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/context.md §"Hidden Context"]`. (`S3-OPS-02`, `S3-OPS-04`)

#### 5.1.5 Security specific to the platform

| Rule | How in Laravel | Meets |
|---|---|---|
| Debug off | `APP_DEBUG=false` in every shared environment: "If the `APP_DEBUG` variable is set to `true` in production, you risk exposing sensitive configuration values" `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/deployment.md §"Debug Mode"]` | `S3-SEC-20` |
| Problem Details | One renderer in `bootstrap/app.php` `withExceptions()`: every API exception becomes `application/problem+json` with the ICTA members; JSON rendering decided with `shouldRenderJsonWhen()` for `api/*` `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/errors.md §"Rendering Exceptions as JSON"]` | `S3-API-09`, `S3-SEC-21` |
| Token validation | For tokens from the government IdP: a guard that validates the JWT against the IdP's JWKS (a maintained JWT library; industry practice: Laravel has no built-in resource-server JWT guard). **Sanctum** only for first-party or partner tokens the backend issues itself, with `expiration` set to **≤ 60 minutes**, its token model replaced (`Sanctum::usePersonalAccessTokenModel`) by one that finds, issues and prunes tokens through stored procedures (§4.4), pruning scheduled daily, and `last_used_at` updates off, because Sanctum tokens never expire by default `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/sanctum.md §"Token Expiration"]`. **Passport** only if the backend must be an OAuth authorisation server (D-18) | `S3-IAM-01`, `-02`, `-04`, `-08` |
| Token abilities | Scope checks with Sanctum token abilities middleware or the JWT `scope` claim on every route `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/sanctum.md §"Token Ability Middleware"]` | `S3-IAM-03` |
| Deny by default | Every route group sits behind `auth:<guard>`; every controller action is authorised with a **policy** (`#[Authorize(...)]` attribute, `can` middleware or `Gate::authorize()`) `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/controllers.md §"Authorization Attributes"]`; `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/authorization.md §"Via Middleware"]`. A feature test walks the route list and fails for any API route without `auth` and an authorisation middleware or attribute | `S3-SEC-12` |
| Object-level checks | Policy methods receive the model and check ownership or jurisdiction; FormRequest `authorize()` calls the policy for the target record `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/validation.md §"Authorizing Form Requests"]`. The `SessionUserId` also goes to the procedure | `S3-SEC-11` |
| Validation and unknown fields | A **FormRequest** for every write, marked `#[FailOnUnknownFields]` (or enabled globally) so undeclared fields are rejected `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/validation.md §"Failing on Unknown Fields"]`; controllers use `$request->validated()`, never `$request->all()` | `S3-SEC-07`, `S3-SEC-13`, `S3-API-07` |
| Rate limits | Named limiters in a service provider with `RateLimiter::for()` and `Limit::perMinute()->by(...)`, keyed by API client and by user `[Backend-Standards/Development/Laravel-PHP/Laravel-Architecture/routing.md §"Defining Rate Limiters"]`: `api-key` 1,000/min, `user` 100/min; stricter limiters for sign-in, OTP and uploads | `S3-SEC-16`, `S3-SEC-17`, `S3-API-12` |
| Encryption and keys | `APP_KEY` from the secrets manager; rotation with `APP_PREVIOUS_KEYS` `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/encryption.md §"Gracefully Rotating Encryption Keys"]`; column encryption for Restricted fields with keys outside the database (`S3-PRV-03`) | `S3-SEC-25`, `S3-SEC-27` |
| Password hashing (only with a D-18 local-account record) | `argon2id` driver with tuned work factors `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/hashing.md §"Adjusting The Argon2 Work Factor"]` | `S3-SEC-28` |
| Uploads | Validate `file`, `mimes`/`mimetypes` and `max`; store with generated names on a non-public disk; scan before processing; never use the client file name for the path `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/OWASP Laravel Cheat Sheet.md §"Unrestricted File Uploads"]` | `S3-SEC-09` |
| Path traversal and open redirects | No file paths or redirect targets from input `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/OWASP Laravel Cheat Sheet.md §"Path Traversal"]`; §"Open Redirection" | `S3-SEC-07`, `S3-SEC-18` |
| Sessions and CSRF | A pure API uses no session or CSRF middleware. If the backend serves a first-party SPA with Sanctum cookies, CSRF protection and `SameSite` cookies apply (Playbook 2D owns that tier) `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/sanctum.md §"CSRF Protection"]` | `S3-SEC-20` |
| PHP runtime | `expose_php = Off`, `display_errors = Off`, `log_errors = On`, `allow_url_include = Off`, upload limits set, dangerous functions disabled where not needed `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/OWASP PHP Configuration Cheat Sheet.md §"PHP error handling"]`; §"PHP general settings"; §"PHP executable handling" | `S3-SEC-20` |
| Security headers | A middleware adds `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` on personal data and removes framework banners `[Backend-Standards/Development/Laravel-PHP/Laravel-Security/OWASP Laravel Cheat Sheet.md §"Security Headers"]` | `S3-API-17`, `S3-SEC-20` |
| Health route | Laravel's `/up` health route (or a renamed one) with a `DiagnosingHealth` listener that checks the database and queue `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/deployment.md §"The Health Route"]`; exposed only to the load balancer, not the public gateway | `S3-API-18` |

#### 5.1.6 Testing

| Level | Tool and rule | Target |
|---|---|---|
| Unit | **Pest** (or PHPUnit) for Actions, Domain, Policies and validators, with the container mocked `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/mocking.md]` | ≥ 80% lines of `app/Actions`, `app/Domain`, `app/Policies` |
| Feature (HTTP) | Laravel HTTP tests for every route: success, validation error, 401, 403 for each wrong role, 404 vs 403 policy, Problem Details shape `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/http-tests.md]` | Every operation in the OpenAPI |
| Database | Against the real engine in a container (not SQLite), with `RefreshDatabase` `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/database-testing.md §"Resetting the Database After Each Test"]`; procedures tested in tSQLt or pgTAP (§4.11) | Every repository method |
| Outbound | `Http::fake()` plus `preventStrayRequests()`; malformed and slow responses | Every integration |
| Coverage gate | `php artisan test --coverage --min=80` (Xdebug or PCOV) fails the build below the threshold `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/testing.md §"Enforcing a Minimum Coverage Threshold"]` | 80 |
| Parallel | `php artisan test --parallel` for speed, with one database per process `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/testing.md §"Running Tests in Parallel"]` | — |

Put `--coverage --min=…` **before** any PHPUnit option (`--testsuite`, `--filter`); `artisan test` stops reading its own options at the first one it does not know, and the minimum is then ignored. A second floor check on the Clover report guards against this.

The `.env.testing` file holds only test values and no real secrets `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/testing.md §"The .env.testing Environment File"]`.

#### 5.1.7 Static analysis and lint configuration

**Pint** (`pint.json`). Pint's documentation shows the `preset` key and the presets `laravel`, `per`, `psr12`, `symfony` and `empty` `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/pint.md §"Configuring Pint"]`; §"Presets". This file adds two PHP CS Fixer rules that the documentation says may be used (§"Rules"):

```json
{
    "preset": "per",
    "rules": {
        "declare_strict_types": true,
        "no_unused_imports": true
    }
}
```

CI runs `./vendor/bin/pint --test` (check only). The documentation's GitHub Actions example **commits** fixes back to the branch `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/pint.md §"GitHub Actions"]`; this file does not use that pattern, because pipeline write access to protected branches breaks `S3-SSC-05`.

**PHPStan with Larastan** (`phpstan.neon.dist`). Larastan's README gives this starting file, at level 5 `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/Larastan README.md §"✨ Getting Started In 3 Steps"]`:

```neon
includes:
    - vendor/larastan/larastan/extension.neon
    - vendor/nesbot/carbon/extension.neon

parameters:
    paths:
        - app/
    # Level 10 is the highest level
    level: 5
```

This file raises it: **level 8 minimum for new code** (level 6 reports missing type hints; level 8 reports calls on nullable types; levels are cumulative, 0 to 10) `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/PHPStan Rule Levels.pdf, p.2]`; **level 10 should** be used for `app/Domain` and `app/Policies`. Add `tests/` and `database/` to `paths`, and the `phpstan-strict-rules` extension that the PHPStan page recommends for extra strictness (p.2). On an existing codebase, a **baseline** may hold old errors while new code meets the level `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/Larastan README.md §"Baseline file"]`; the baseline may only shrink, and inline `@phpstan-ignore` needs a reason in review.

```neon
includes:
    - vendor/larastan/larastan/extension.neon
    - vendor/nesbot/carbon/extension.neon
    - vendor/phpstan/phpstan-strict-rules/rules.neon
parameters:
    paths: [app/, database/, routes/, tests/]
    level: 8
    checkUninitializedProperties: true
```

**SAST and secrets** (§6): a PHP-aware SAST tool with SQL-injection, command-injection and SSRF rules (for example Semgrep's PHP and Laravel rule packs; industry practice) and a secret scanner. A rule fails the build on `DB::raw(`, `whereRaw(`, `selectRaw(` or `statement(` with string concatenation or interpolation (`S3-SEC-06`), and on `Model::unguard`, `$guarded = []` and `forceFill(` (`S3-SEC-13`).

#### 5.1.8 Performance budgets

| Budget | Value | How it is checked |
|---|---|---|
| API latency (from P3 §14.3) | Reads p95 ≤ 300 ms, p99 ≤ 800 ms; writes p95 ≤ 1 s, at the gateway | k6 load test in the perf environment (D-26) |
| Queries per request | No N+1: `preventLazyLoading` outside production; ≤ 1 procedure call per read endpoint where the design allows | Feature tests fail on lazy loading |
| Boot | `php artisan optimize` in every deployment (config, events, routes, views cached) `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/deployment.md §"Optimization"]`; OPcache on | Deployment script |
| Workers | Octane **may** be used for high-throughput services after a load test shows the need; state must not leak between requests `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/octane.md]` | Load and soak test |
| Queues | Horizon for Redis queues, with wait-time alerts `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/horizon.md]`; batch windows with 30% headroom (P3 §14.3) | Dashboards (D-42) |

#### 5.1.9 Accessibility

As §4.9: generated PDFs (certificates, receipts) are tagged and accessible [KS2952 11, pp.48–60]; mail templates (`resources/views/mail`) use semantic HTML and plain-text alternatives; translation files `lang/en` and `lang/sw` hold every user-facing message (§4.8); validation messages name the field.

#### 5.1.10 Build, signing and release

1. `composer install --no-dev --prefer-dist --classmap-authoritative` from `composer.lock` in a clean build stage; `composer audit` gate.
2. Container image built from a minimal, pinned PHP-FPM (or FrankenPHP) base `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/deployment.md §"FrankenPHP"]`, non-root, read-only file system except `storage/` and `bootstrap/cache/` (writable directories per §"Directory Permissions") (`S3-ARC-05`, `S3-ARC-06`).
3. Nginx in front with the configuration from §"Nginx" of the deployment page (front controller only; `.env` and hidden files never served).
4. CycloneDX SBOM → image signed → SLSA provenance → private registry (P3 §17 step 6; `S3-SSC-07`, `-08`, `-10`).
5. Deployment: run SQL migrations (pipeline login), then `php artisan optimize`, then switch traffic (blue-green or canary); `php artisan queue:restart` so workers load the new code `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/deployment.md §"Reloading Services"]`. An API with no `resources/views` sets `'paths' => []` in `config/view.php`, otherwise `optimize` fails at `view:cache`; add the path back when mail templates arrive (§5.1.9).
6. The **same signed image** goes to test, UAT and production (`S3-SSC-09`).

#### 5.1.11 Upgrade policy and support windows

- Laravel ships **one major a year** with **two years of security fixes** and no LTS `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/releases.md §"Support Policy"]`. Plan the next major within **12 months** of its release, and never run a major past its security end date (Laravel 13: 17 Mar 2028) (`S3-SSC-12`; Std 6.3.1.33, p.25).
- Follow the official upgrade guide in order of impact `[Backend-Standards/Development/Laravel-PHP/Laravel-Quality-and-Release/upgrade.md §"High Impact Changes"]`; run the full regression and security suites; record the upgrade as a CR (D-08).
- PHP: stay on a version Laravel supports and php.net still patches; move off a PHP minor before its security end date (8.5: 31 Dec 2029) `[Backend-Standards/Development/Laravel-PHP/PHP-Language-and-Style/PHP Supported Versions.pdf, p.3]`.
- Patch releases of Laravel, PHP and packages are applied monthly, and security patches within `S3-SEC-04`'s times.

---

### 5.2 Node.js (TypeScript, with NestJS or Express)

Local sources: `Backend-Standards/Development/Nodejs/` (`Nodejs-Core/`: Node.js security, event loop, production, releases, errors, ESM, permission model, test runner, Node Best Practices; `Nodejs-Security/`: OWASP Node.js, NPM and Prototype Pollution cheat sheets and the Node.js security policy; `Express/`: security, performance and error-handling guides; `NestJS/`: 23 v12 Markdown pages; `TypeScript-Lint-and-Dependencies/`: a copy of the shared TypeScript set used by D2). Rules marked **[Nest]** or **[Express]** apply to that framework only; everything else applies to both.

#### 5.2.1 Language and style rules

| Rule | Source |
|---|---|
| **TypeScript only** for application code (no plain `.js` except generated or config files), compiled with `strict: true` plus `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noImplicitOverride`, `noFallthroughCasesInSwitch`, `noUnusedLocals` and `noUnusedParameters` | `[Backend-Standards/Development/Nodejs/TypeScript-Lint-and-Dependencies/Language-and-Style/TypeScript TSConfig Reference (strict options).pdf, p.1]`; D2 §4.3 (same settings) |
| **ES modules** (`"type": "module"`); NestJS 12 core packages are ESM-first (§3.2) | `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js ECMAScript Modules.pdf]` |
| No `any` in application code (use `unknown` and narrow); no non-null assertions on external data; types for all request and response payloads generated from, or checked against, the OpenAPI | `[Backend-Standards/Development/Nodejs/TypeScript-Lint-and-Dependencies/Language-and-Style/TypeScript Do's and Don'ts.pdf]` |
| Every `async` call is awaited or explicitly handled; no floating promises; errors are `Error` subclasses with a `cause` where wrapping `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Errors API.pdf, p.3]` | typescript-eslint `no-floating-promises` (§5.2.7) |
| Never block the event loop: no synchronous file, crypto or compression calls on the request path; large `JSON.parse`/`JSON.stringify` and regular expressions on input are bounded `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Don't Block the Event Loop.pdf, pp.6–9]` | `S3-SEC-16` (resource limits) |
| Formatting by **Prettier** (no style debates in review) `[Backend-Standards/Development/Nodejs/TypeScript-Lint-and-Dependencies/Lint-and-Format/Prettier Rationale.pdf]` | D2 §4.4 (shared config) |
| Style guide: Google TypeScript Style Guide where ESLint is silent (community, rank 6 in §2) | `[Backend-Standards/Development/Nodejs/TypeScript-Lint-and-Dependencies/Language-and-Style/Google TypeScript Style Guide.pdf]` |

#### 5.2.2 Project structure and architecture

**[Nest]** One **module** per bounded context, with controllers, providers and its repository; dependency injection for everything `[Backend-Standards/Development/Nodejs/NestJS/modules.md]`; `[Backend-Standards/Development/Nodejs/NestJS/fundamentals-dependency-injection.md]`:

```
src/
├── main.ts                     # bootstrap: security headers, global pipes, filter, guards, shutdown hooks
├── app.module.ts               # ConfigModule (schema-validated), ThrottlerModule, auth, authz
├── common/
│   ├── problem-details.filter.ts   # the one global exception filter (S3-API-09)
│   ├── correlation.middleware.ts   # requestId + traceparent into AsyncLocalStorage
│   └── db/                         # connection pool provider; procedure-call helper
└── permits/
    ├── permits.module.ts
    ├── permits.controller.ts       # thin: DTO in → service → response DTO out
    ├── dto/                        # request DTOs (class-validator) or Standard Schema schemas
    ├── permit-approval.service.ts  # application layer
    ├── permit.policy.ts            # authorisation rules (S3-SEC-11, -12)
    ├── permit.repository.ts        # interface
    └── sql-permit.repository.ts    # stored-procedure calls (§5.2.3)
```

**[Express]** The same layers, wired by hand: `routes/` (routers, one per resource) → `controllers/` → `services/` → `repositories/`; validation, authentication, authorisation and error middleware are explicit and registered in a fixed order in `app.ts` (security headers → body limits → correlation → authentication → routes with per-route authorisation and validation → 404 → error handler). A small composition root builds the object graph; there is no global mutable state.

Both: **configuration is validated at start-up** and the process exits if it is invalid. **[Nest]** `ConfigModule.forRoot({ validationSchema })` with a Standard Schema (for example Zod) "throw[s] an exception during application startup if required environment variables haven't been provided" `[Backend-Standards/Development/Nodejs/NestJS/application-configuration.md §"Schema validation"]`. **[Express]** Parse `process.env` with the same schema library at start-up. Run with `NODE_ENV=production` in every shared environment `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Development vs Production.pdf, p.13]`, but **never** switch security behaviour on `NODE_ENV`: the Node.js page explains why branching on it is an antipattern (p.14). Security settings are explicit configuration values.

#### 5.2.3 State and data

- **Default: stored procedures through a repository provider** (§4.4). NestJS "is database-agnostic"; connecting means loading the database driver and exposing it as a provider `[Backend-Standards/Development/Nodejs/NestJS/data-overview.md §"Overview"]`. Use the driver directly (`pg`, `mssql`, `mysql2`) with parameter placeholders; the ORMs that page lists (TypeORM, Drizzle, Prisma, MikroORM, Sequelize) are for the **D-18 ORM deviation** only.

```ts
@Injectable()
export class SqlPermitRepository implements PermitRepository {
  constructor(@Inject(PG_POOL) private readonly pool: Pool) {}

  async updateStatus(cmd: UpdateStatus, ctx: SessionContext): Promise<void> {
    // Placeholders only: values never enter the SQL text (S3-SEC-06; Std Annex 9, p.141)
    const result = await this.pool.query(
      'CALL core.usp_application_update_status($1, $2, $3, $4, $5, $6)',
      [cmd.permitId, cmd.newStatus, cmd.rowVersion, ctx.userId, ctx.correlationId, ctx.batchRunId ?? null],
    );
    if (result.rows[0]?.affected === 0) throw new ConcurrencyConflict(cmd.permitId); // → 412 (S3-API-11)
  }
}
```

- **No string-built SQL anywhere**: template literals inside a query call fail the lint and SAST rules (§5.2.7).
- **Prototype pollution**: never merge request bodies into objects with recursive merge helpers; use `Map`/`Set` or objects created with `Object.create(null)` for keyed data from input; consider `--disable-proto=delete` `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP Prototype Pollution Prevention Cheat Sheet.md §"Suggested protection mechanisms"]`; §"Node.js configuration flag". (`S3-SEC-08`)
- **Request-scoped context** (user, correlation ID, trace ID) lives in `AsyncLocalStorage`, not in module-level variables. **[Nest]** Policies and services are singletons shared by all requests and must stay stateless `[Backend-Standards/Development/Nodejs/NestJS/security-authorization.md §"Production checklist"]`.
- **Queues** **[Nest]** `@nestjs/bullmq` (or the MCDA's broker client) `[Backend-Standards/Development/Nodejs/NestJS/application-queues.md]`; job payloads carry IDs, not personal data; if they must carry personal data, encrypt the payload (`S3-PRV-03`).
- **Caching**: never cache authorised responses by URL. NestJS's own checklist warns that a URL cache "would serve Bob's order to Alice" `[Backend-Standards/Development/Nodejs/NestJS/security-authorization.md §"Production checklist"]`. Cache below the authorisation check, or per user. (`S3-SEC-11`)

#### 5.2.4 Calling the backend contract

- **Publishing.** **[Nest]** Controllers and DTOs match `api/openapi.yaml`; `@nestjs/swagger` (or the Standard Schema converter) **may** generate a document, but the **hand-written contract is the source of truth** and CI compares the generated document with it (`S3-API-01`) `[Backend-Standards/Development/Nodejs/NestJS/openapi-introduction.md]`. The Swagger UI is not served in production through the public gateway (`S3-SEC-22`). **[Express]** Validate requests and responses against the OpenAPI at runtime with an OpenAPI validator middleware (industry practice), so the contract **is** the validation schema.
- **Consuming.** Use the platform `fetch` (or `undici`) with an `AbortSignal.timeout()` on every call, a retry policy for idempotent calls only, a circuit breaker, and schema validation of every response (`S3-SEC-19`, `S3-OPS-13`). Hosts come from an allow-list in configuration (`S3-SEC-18`). TLS verification is never disabled (`NODE_TLS_REJECT_UNAUTHORIZED=0` is forbidden and checked in CI) (`S3-SEC-26`).
- **Correlation.** A middleware reads or creates `requestId`, echoes it in responses, and puts it and the W3C `traceparent` into the async context; outbound calls forward them (`S3-API-15`, `S3-OPS-08`). **[Nest]** Requests can be tied to logs through the trace ID `[Backend-Standards/Development/Nodejs/NestJS/application-logger.md §"Correlating logs with requests"]`; an observability SaaS **must not** receive logs or traces with personal data unless it meets the residency rule (`S3-PRV-12`).

#### 5.2.5 Security specific to the platform

| Rule | How in Node.js | Meets |
|---|---|---|
| Security headers | **[Nest]** `app.useSecurityHeaders()` (NestJS 12.1+, Helmet 8 defaults, removes `X-Powered-By`) `[Backend-Standards/Development/Nodejs/NestJS/security-helmet.md §"Default headers"]`; pin NestJS **≥ 12.1** for this. **[Express]** `helmet()` and `app.disable('x-powered-by')` `[Backend-Standards/Development/Nodejs/Express/Express Security Best Practices.pdf, p.4]`. Add `Cache-Control: no-store` on personal data | `S3-SEC-20`, `S3-API-17` |
| CORS | **Off** for system-to-system APIs. NestJS warns that `enableCors()` without an `origin` option answers `Access-Control-Allow-Origin: *`, and that `origin: true` with `credentials: true` lets any site act for a signed-in user `[Backend-Standards/Development/Nodejs/NestJS/security-cors.md §"Default allowed origins"]`. Where a browser client exists, list its origins explicitly | `S3-SEC-20` |
| Validation | **[Nest]** Global `ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true })` so undeclared properties are rejected `[Backend-Standards/Development/Nodejs/NestJS/application-validation.md §"Stripping properties"]`; with Standard Schema, use strict objects (`z.strictObject()`), which reject unknown keys (§"Unknown properties"). **[Express]** OpenAPI validator or a schema per route with unknown properties rejected. Both: `express.json({ limit: '100kb' })` or the Nest body limit set per route class (OWASP "Set request size limits") `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP Nodejs Security Cheat Sheet.md §"Set request size limits"]` | `S3-SEC-07`, `S3-SEC-13`, `S3-API-07`, `S3-SEC-16` |
| Error responses | One global handler. **[Nest]** a catch-all exception filter that renders Problem Details; the `errorCode` option on `HttpException` carries the catalogue code `[Backend-Standards/Development/Nodejs/NestJS/exception-filters.md §"Machine-readable error codes"]`; §"Catch everything". **[Express]** a final error-handling middleware (four arguments) that never calls the built-in handler, which would print stack traces outside production `[Backend-Standards/Development/Nodejs/Express/Express Error Handling.pdf, p.4]`. route handlers and middleware that return a rejected Promise call `next(value)` automatically (p.1) | `S3-API-09`, `S3-SEC-21` |
| Authentication | Validate the IdP's JWT access tokens with a maintained JOSE library against the JWKS (`jose` or the NestJS Passport JWT strategy; industry practice). **[Nest]** Register authentication as a singleton `APP_GUARD` ahead of authorisation `[Backend-Standards/Development/Nodejs/NestJS/security-authorization.md §"Production checklist"]`. The NestJS 12 `AuthenticationModule` (sign-up, sessions, magic links) `[Backend-Standards/Development/Nodejs/NestJS/security-authentication.md]` is **not** used where a government IdP exists (`S3-IAM-01`); its use needs a D-18 record | `S3-IAM-01`, `-02`, `-03` |
| Authorisation | **[Nest]** The authorisation module's guard **denies any handler that declares no check** and logs each at startup; every `@Can.Anyone()` is reviewed; record checks go in services after loading the record; denials are audited through `AuthorizationEvents` `[Backend-Standards/Development/Nodejs/NestJS/security-authorization.md §"Production checklist"]`; or a custom guard with the same deny-by-default behaviour `[Backend-Standards/Development/Nodejs/NestJS/guards.md §"Binding guards"]`. **[Express]** an authorisation middleware is **required on every route**; a test walks `app.router` and fails for any route without it | `S3-SEC-11`, `S3-SEC-12`, `S3-OPS-03` |
| Rate limits | **[Nest]** `@nestjs/throttler` bound globally with `APP_GUARD`, configured to the ICTA defaults, with named stricter throttlers for sign-in and OTP; behind a proxy, configure the trusted proxy so the client IP is real `[Backend-Standards/Development/Nodejs/NestJS/security-rate-limiting.md §"Multiple Throttler Definitions"]`; §"Proxies". **[Express]** a rate-limit middleware with a shared store; brute-force protection on authentication `[Backend-Standards/Development/Nodejs/Express/Express Security Best Practices.pdf, p.7]` | `S3-SEC-16`, `S3-SEC-17`, `S3-API-12` |
| Secrets in config | Read from the secrets manager at start-up or through the platform's secret mount; JWT signing secrets ≥ 32 bytes from a secret manager, never from code `[Backend-Standards/Development/Nodejs/NestJS/security-authorization.md §"Production checklist"]` | `S3-SEC-27` |
| Log redaction | **[Nest]** `ConsoleLogger({ json: true, redact: [...] })` with `password`, `authorization`, `token`, ID-number and phone fields; never interpolate secrets into message strings, because redaction does not apply to them `[Backend-Standards/Development/Nodejs/NestJS/application-logger.md §"Redacting sensitive values"]`. **[Express]** a JSON logger with the same redaction list (the Express guide recommends a logging library such as Pino over `console.log`) `[Backend-Standards/Development/Nodejs/Express/Express Performance and Reliability Best Practices.pdf, p.3]` | `S3-OPS-02`, `S3-OPS-04` |
| Dangerous functions | No `eval`, `new Function`, `child_process.exec` with input, `vm` for untrusted code; regular expressions on input checked for catastrophic backtracking `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP Nodejs Security Cheat Sheet.md §"Do not use dangerous functions"]`; §"Stay away from evil regexes" | `S3-SEC-08` |
| HTTP parameter pollution | Reject or normalise repeated query parameters before validation `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP Nodejs Security Cheat Sheet.md §"Prevent HTTP Parameter Pollution"]` | `S3-SEC-07` |
| Process errors | Do not keep running after an unknown error: log, flush, exit, and let the orchestrator restart; listening for `uncaughtException` to carry on is "crude" `[Backend-Standards/Development/Nodejs/Express/Express Performance and Reliability Best Practices.pdf, p.5]`; handle `error` events on emitters `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP Nodejs Security Cheat Sheet.md §"Listen to errors when using EventEmitter"]` | `S3-SEC-21`, `S3-OPS-14` |
| HTTP server hardening | Set `headersTimeout`, `requestTimeout` and `keepAliveTimeout` and a maximum header size; keep Node.js patched against request smuggling `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Security Best Practices.pdf, pp.1–4]` | `S3-SEC-16` |
| Permission model | The Node.js permission model (`--permission` with `--allow-fs-read`, `--allow-net` …) **may** be used to restrict a service's file-system and child-process access; test first in audit mode. It is not a sandbox for untrusted code `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Permission Model.pdf, pp.1, 3, 6]` | `S3-ARC-06` (defence in depth) |
| Password hashing (only with a D-18 local-account record) | Argon2id through a maintained binding, or `crypto.scrypt` at the cheat sheet's work factors; **[Nest]** see `[Backend-Standards/Development/Nodejs/NestJS/security-encryption-hashing.md]` | `S3-SEC-28` |

#### 5.2.6 Testing

| Level | Tool and rule | Target |
|---|---|---|
| Unit | **Vitest** (the NestJS default for new projects) with `@nestjs/testing`'s `Test.createTestingModule` to swap providers `[Backend-Standards/Development/Nodejs/NestJS/fundamentals-unit-testing.md §"Testing utilities"]`; **[Express]** Vitest or the built-in `node:test` runner `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Test Runner.pdf]` | ≥ 80% lines of services, policies and domain code |
| End-to-end (HTTP) | Supertest against the bootstrapped app with the real global pipes, filters and guards `[Backend-Standards/Development/Nodejs/NestJS/fundamentals-unit-testing.md §"End-to-end testing"]`; role-switching, unknown-field, oversized-body and token tests for every route | Every OpenAPI operation |
| Authorisation | A test signs in and calls a protected route, proving authentication runs before authorisation; a test that a route without a declared check is refused `[Backend-Standards/Development/Nodejs/NestJS/security-authorization.md §"Production checklist"]` | Every route |
| Integration | Testcontainers with the real database engine and procedures | Every repository |
| Logs | Assert on logs: a denied request writes the security event and redacts the token `[Backend-Standards/Development/Nodejs/NestJS/fundamentals-unit-testing.md §"Asserting on logs"]` | Each security event type |
| Coverage gate | Vitest coverage thresholds (lines 80) in `vitest.config.ts`; with `node:test`, `--experimental-test-coverage` and the line, branch and function thresholds `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Test Runner.pdf, pp.14, 54]` | 80 |

#### 5.2.7 Static analysis and lint configuration

**ESLint** uses the same flat-config base as the frontend (D2 §4.4), so a full-stack team has one rule set. typescript-eslint's documentation gives the typed configuration `[Backend-Standards/Development/Nodejs/TypeScript-Lint-and-Dependencies/Lint-and-Format/typescript-eslint Shared Configs.pdf, p.10]`:

```js
// eslint.config.mjs: from the typescript-eslint "recommended-type-checked" example (p.10)
export default defineConfig(
  {
    files: ['**/*.{js,ts}'],
    extends: [js.configs.recommended, tseslint.configs.recommendedTypeChecked],
    languageOptions: { parserOptions: { projectService: true } },
  },
  { files: ['**/*.js'], extends: [tseslint.configs.disableTypeChecked] },
);
```

This file changes it to **`strictTypeChecked`** (which "contains all of recommended, recommended-type-checked, and strict") (p.6), and adds backend rules. typescript-eslint warns that the strict configs are not stable under SemVer and suit teams proficient in TypeScript (pp.5–6), so pin its version and review rule changes on upgrade:

```js
// eslint.config.mjs (this file's backend configuration)
import js from '@eslint/js';
import tseslint from 'typescript-eslint';
import { defineConfig } from 'eslint/config';

export default defineConfig(
  {
    files: ['src/**/*.ts', 'test/**/*.ts'],
    extends: [js.configs.recommended, tseslint.configs.strictTypeChecked],
    languageOptions: { parserOptions: { projectService: true } },
    rules: {
      '@typescript-eslint/no-floating-promises': 'error',
      '@typescript-eslint/no-explicit-any': 'error',
      'no-eval': 'error',
      'no-implied-eval': 'error',
      'no-new-func': 'error',
      'no-console': 'error',                                  // use the logger (§4.5)
      'max-lines': ['warn', { max: 250, skipComments: true }], // module size (§4.2)
      'max-lines-per-function': ['warn', { max: 40, skipComments: true }],
      'no-restricted-syntax': ['error', {
        // SQL text built with template literals inside a query call (S3-SEC-06)
        selector: "CallExpression[callee.property.name=/^(query|execute|raw)$/] > TemplateLiteral[expressions.length>0]",
        message: 'Use parameter placeholders; never interpolate values into SQL.',
      }],
    },
  },
  { files: ['**/*.js'], extends: [tseslint.configs.disableTypeChecked] },
);
```

**Type check**: `tsc --noEmit` as its own CI step. **SAST**: a JavaScript/TypeScript SAST with Node and Express or NestJS rules (for example Semgrep or CodeQL; the OWASP cheat sheet recommends running security linters `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP Nodejs Security Cheat Sheet.md §"Run security linters"]`). **Dependencies**: `npm ci --ignore-scripts`, `npm audit --audit-level=high`, `npm audit signatures` (§4.7).

#### 5.2.8 Performance budgets

| Budget | Value | How it is checked |
|---|---|---|
| API latency | As P3 §14.3: reads p95 ≤ 300 ms, p99 ≤ 800 ms; writes p95 ≤ 1 s | k6 (D-26) |
| Event-loop delay | p99 event-loop delay ≤ 100 ms under peak load (industry practice); alert on sustained lag `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP Nodejs Security Cheat Sheet.md §"Monitor the event loop"]` | Metrics (`S3-OPS-09`) |
| CPU-heavy work | Moved off the event loop to worker threads or a job queue `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Don't Block the Event Loop.pdf, p.11]` | Review; load test |
| Compression | At the reverse proxy, not in Node, for high-traffic services `[Backend-Standards/Development/Nodejs/Express/Express Performance and Reliability Best Practices.pdf, pp.1–2]` | Configuration review |
| Restarts | Under a process manager or orchestrator that restarts on crash `[Backend-Standards/Development/Nodejs/Express/Express Performance and Reliability Best Practices.pdf, pp.8–9]`; graceful shutdown hooks drain requests | Resilience test (D-26) |

#### 5.2.9 Accessibility

As §4.9. Mail and PDF templates live in the module that sends them, with English and Kiswahili variants and tagged-PDF output; error `title`/`detail` come from the message catalogue.

#### 5.2.10 Build, signing and release

1. `npm ci --ignore-scripts` from `package-lock.json` (with the reviewed allow-list for packages that need build scripts); `npm audit` and signature checks (§4.7).
2. `tsc` build in a builder stage; the runtime image is a minimal Node 26 base (distroless or slim), `NODE_ENV=production`, **non-root**, read-only root file system, only `dist/` and production `node_modules` (`npm ci --omit=dev`) (`S3-ARC-05`, `S3-ARC-06`).
3. Start with `node dist/main.js` directly (not `npm start`), so signals reach the process and shutdown hooks run.
4. CycloneDX SBOM (`@cyclonedx/cyclonedx-npm`) → image signed → SLSA provenance → private registry (P3 §17 step 6).
5. The **same signed image** is promoted through test, UAT and production (`S3-SSC-09`).
6. Internal packages, if published to the MCDA registry, use trusted publishing with provenance `[Backend-Standards/Development/Nodejs/Nodejs-Security/OWASP NPM Security Cheat Sheet.md §"11) Use trusted publishers for secure package publishing"]`.

#### 5.2.11 Upgrade policy and support windows

- **Node.js**: run only Active LTS or Maintenance LTS releases ("Production applications should only use Active LTS or Maintenance LTS releases") `[Backend-Standards/Development/Nodejs/Nodejs-Core/Node.js Releases (LTS schedule).pdf, p.1]`. From Node 27, every major becomes LTS on an annual cycle (p.1): plan one runtime upgrade a year and finish it before the running line leaves Maintenance LTS.
- **NestJS**: no published support policy, so stay on the current major and upgrade within six months of a new major (the v11 → v12 CLI upgrade path, §3.2). Record the missing policy as a risk in D-18.
- **Express**: stay on 5.x; follow the Express security releases; do not use deprecated or vulnerable versions `[Backend-Standards/Development/Nodejs/Express/Express Security Best Practices.pdf, p.1]`.
- **TypeScript and lint tools**: upgrade with the frontend (D2 §3.2) so the shared lint base stays one set.
- Node.js security releases (for example the one announced for 9 Dec 2026) are applied within `S3-SEC-04`'s times; the Node.js security policy explains how they are disclosed `[Backend-Standards/Development/Nodejs/Nodejs-Security/Node.js Security Policy (SECURITY.md).md]`.

---

### 5.3 Django with Django REST Framework (Python)

Local sources: `Backend-Standards/Development/Django-Python/` (`Python-Language-and-Style/`: PEP 8, PEP 257, PEP 484, Google Python Style Guide, Ruff, pyproject.toml, the `secrets` module and Python version status; `Django-Architecture/`, `Django-Security/`, `Django-Quality-and-Release/`: Django 6.1 documentation pages as PDFs; `Django-REST-Framework/`: authentication, permissions, serializers, throttling, versioning and testing; the OWASP Django and DRF cheat sheets).

#### 5.3.1 Language and style rules

| Rule | Source |
|---|---|
| **Python 3.14**; **PEP 8** style, enforced by **Ruff** as linter and formatter (Ruff's default line length is 88, the same as Black) | `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/PEP 8 Style Guide for Python Code.pdf]`; `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/Ruff Configuration.pdf, pp.2–3]` |
| Django's own coding style uses black, flake8 and isort; Ruff covers the same checks in one tool, so a project uses Ruff instead of the three | `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Coding Style.pdf, pp.1–2]` |
| **Type hints** on every function signature and class attribute (PEP 484), checked in CI with a type checker and Django stubs (the checker is industry practice, §3.4) | `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/PEP 484 Type Hints.pdf]` |
| Docstrings on every public module, class and function (PEP 257); the module docstring carries the D-12 header (§4.2) | `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/PEP 257 Docstring Conventions.pdf, pp.2, 4]` |
| Random tokens, codes and nonces come from the **`secrets`** module, never `random`, which "is designed for modelling and simulation, not security or cryptography" | `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/Python secrets module.pdf, p.1]`; `S3-SEC-29` |
| Project metadata, dependencies and tool settings in **`pyproject.toml`**, with `requires-python` pinned and development tools in `[dependency-groups]` | `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/Writing pyproject.toml (PyPA).pdf, p.1]` |
| No `eval`, `exec`, `pickle` on untrusted data, `yaml.load` without a safe loader, or `subprocess` with `shell=True` on input (`S3-SEC-08`) | `[Backend-Standards/Development/Django-Python/Django-Security/OWASP Django REST Framework Cheat Sheet.md §"RCE"]` |

#### 5.3.2 Project structure and architecture

One Django **project** with one **app per bounded context**; apps are kept small and reusable `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Reusable Apps.pdf]`; Django's design philosophy of loose coupling applies `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Design Philosophies.pdf]`:

```
pyproject.toml
src/
├── config/
│   ├── settings/
│   │   ├── base.py         # secure defaults; reads os.environ; fails if a required value is missing
│   │   ├── production.py   # DEBUG = False, HSTS, secure cookies, ALLOWED_HOSTS
│   │   └── test.py
│   ├── urls.py             # /api/v1/ only; admin on a non-default path, internal network only
│   └── asgi.py / wsgi.py
└── permits/
    ├── api/
    │   ├── views.py        # thin: permission → serializer → service → serializer
    │   ├── serializers.py  # explicit fields; separate input and output serializers
    │   └── permissions.py  # object-level rules (S3-SEC-11)
    ├── services/           # application layer (approval.py, with the D-12 header)
    ├── repositories.py     # stored-procedure calls (§5.3.3)
    ├── domain.py           # plain Python: dataclasses, value objects, domain errors
    └── tests/
```

- **Settings**: one settings package per environment selected with `DJANGO_SETTINGS_MODULE` `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Settings.pdf, p.1]`; secrets read from the environment or secrets manager, as the deployment checklist shows for `SECRET_KEY` (`os.environ["SECRET_KEY"]`) `[Backend-Standards/Development/Django-Python/Django-Security/Django Deployment Checklist.pdf, p.2]`. A missing required value raises at start-up (§4.6).
- **Views are thin**: DRF class-based views or viewsets call one service function; no queries or business rules in views or serializers' `create()`/`update()`.
- **Sync or async**: use WSGI (Gunicorn) by default; ASGI (Uvicorn, Daphne or Hypercorn) only where the service needs long-lived connections `[Backend-Standards/Development/Django-Python/Django-Quality-and-Release/Django ASGI Deployment.pdf, p.1]`. Synchronous code called from async views is wrapped with `sync_to_async()` `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Async Support.pdf, p.1]`.
- **Background work** (Celery or the MCDA's broker client; industry practice) receives IDs, not personal data, and runs with a `BatchRunId` for batch jobs (P3 §5).

#### 5.3.3 State and data

- **Default: stored procedures through the repository** (§4.4). Django's optimisation guide names raw SQL as the step to take when the ORM is not enough `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Database Access Optimization.pdf, p.2]` (§"Use raw SQL"); the call below is industry practice (the raw-SQL page was not downloaded, §3.4):

```python
from django.db import connection


class SqlPermitRepository:
    def update_status(self, cmd: UpdateStatus, ctx: SessionContext) -> None:
        # Parameters passed separately: never formatted into the SQL string (S3-SEC-06; Std Annex 9, p.141)
        with connection.cursor() as cursor:
            cursor.execute(
                "CALL core.usp_application_update_status(%s, %s, %s, %s, %s, %s)",
                [cmd.permit_id, cmd.new_status, cmd.row_version, ctx.user_id, ctx.correlation_id, ctx.batch_run_id],
            )
            affected = cursor.fetchone()[0]
        if affected == 0:
            raise ConcurrencyConflict(cmd.permit_id)  # → 412 (S3-API-11)
```

On PostgreSQL, writes are procedures with an `OUT` parameter for the affected-row count (`CALL` returns that one row). Reads that return rows are **set-returning functions** called as `SELECT <cols> FROM core.usp_x(%s, …)`, because a procedure cannot return a set to `CALL`.

- **Never** build SQL with f-strings, `%` or `.format()`; Django's security overview says raw queries and custom SQL "should be used sparingly", with user-controlled parameters properly escaped, and asks for caution with `extra()` and `RawSQL` `[Backend-Standards/Development/Django-Python/Django-Security/Django Security Overview.pdf, p.2]`. Ruff's `S608` rule (hard-coded SQL built from strings) is turned on (§5.3.7). (`S3-SEC-06`)
- **Transactions**: wrap each service operation in `transaction.atomic()`; send events, e-mails and tasks with `transaction.on_commit()` so nothing is sent for a rolled-back change `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Transactions.pdf, pp.1, 4]`. `ATOMIC_REQUESTS` **may** be used for simple services, but explicit `atomic()` blocks in services are clearer (p.1).
- **Migrations**: if the D-18 data-access ADR keeps stored procedures, schema changes are SQL files in `db/migrations/` and Django's own models are `managed = False`. If Django migrations are used, every migration's SQL is printed with `sqlmigrate` and reviewed by the DBA before it runs `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Migrations.pdf, p.2]`; `RunSQL` operations carry a reverse SQL statement, because an irreversible operation makes the whole migration irreversible (p.6).
- **If the D-18 ORM deviation is approved**: querysets only (parameterised); `select_related`/`prefetch_related` against N+1 `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Database Access Optimization.pdf, p.3]`; `iterator()` for large reads (p.2); every query still sits behind the repository.
- **Caching**: per-view caches (`cache_page`) are **not** used on authenticated, personal responses; cache reference data, or per-user data with the user in the key `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Caching.pdf, p.8]`. (`S3-SEC-11`, `S3-PRV-03`)

#### 5.3.4 Calling the backend contract

- **Publishing.** Views, serializers and URL paths match `api/openapi.yaml` (`S3-API-01`). A schema generator **may** produce a document for comparison in CI, but the hand-written contract is the source of truth. **URL path versioning** with `ALLOWED_VERSIONS` restricted to the versions in service `[Backend-Standards/Development/Django-Python/Django-REST-Framework/DRF Versioning.pdf, pp.3–4]` (`S3-API-13`). Lists are paged with a **keyset cursor and a maximum page size passed to the stored procedure** (`S3-API-16`); set `DEFAULT_PAGINATION_CLASS = None`, because DRF paginators need a queryset. Use a DRF cursor paginator only where a D-18 record allows ORM reads. Errors go through one custom DRF exception handler that returns Problem Details (§5.3.5).
- **Consuming.** An HTTP client (`httpx` or `requests`; industry practice) with explicit connect and read timeouts on every call, retries with back-off for idempotent calls only, a circuit breaker, TLS verification on, and allow-listed base URLs from settings; responses validated with a serializer or schema before use (`S3-SEC-18`, `S3-SEC-19`, `S3-OPS-13`).
- **Correlation.** A middleware sets `requestId` and the trace context on the request, adds them to a logging filter so every record carries them, and forwards them on outbound calls (`S3-API-15`, `S3-OPS-08`).

#### 5.3.5 Security specific to the platform

| Rule | How in Django and DRF | Meets |
|---|---|---|
| Deployment check | `python manage.py check --deploy` passes with no warnings in CI against the production settings `[Backend-Standards/Development/Django-Python/Django-Security/Django Deployment Checklist.pdf, p.1]`; `[Backend-Standards/Development/Django-Python/Django-Security/OWASP Django Security Cheat Sheet.md §"Django's built-in command check --deploy"]` | `S3-SEC-20` |
| Debug and hosts | `DEBUG = False`; `ALLOWED_HOSTS` set to the service's host names, which Django needs to work when `DEBUG` is off and which protects against host-header attacks `[Backend-Standards/Development/Django-Python/Django-Security/Django Deployment Checklist.pdf, p.2]`; `[Backend-Standards/Development/Django-Python/Django-Security/Django Security Overview.pdf, p.3]` | `S3-SEC-20` |
| Secret key | `SECRET_KEY` from the secrets manager; rotation with `SECRET_KEY_FALLBACKS`, old values removed after the rotation period `[Backend-Standards/Development/Django-Python/Django-Security/Django Deployment Checklist.pdf, p.2]` | `S3-SEC-27` |
| SecurityMiddleware | On, with `SECURE_CONTENT_TYPE_NOSNIFF`, HSTS (`SECURE_HSTS_SECONDS` and include subdomains) at the service or the edge, and `SECURE_PROXY_SSL_HEADER` set **only** when the proxy strips the header from client requests `[Backend-Standards/Development/Django-Python/Django-Security/Django Middleware Reference (SecurityMiddleware).pdf, pp.2–3, 5]` | `S3-SEC-20`, `S3-API-17` |
| Deny by default | `DEFAULT_PERMISSION_CLASSES` set to `IsAuthenticated` plus the project's policy class, because DRF's default allows unrestricted access `[Backend-Standards/Development/Django-Python/Django-REST-Framework/DRF Permissions.pdf, p.3]`; `AllowAny` (p.5) only on the few public endpoints listed in the design, each reviewed. A test walks the URL resolver and fails any view with no permission class beyond the default | `S3-SEC-12` |
| Object-level checks | `has_object_permission()` in a permission class, which DRF runs when the view calls `get_object()` (p.2); it is **not** run on create or on list querysets, so lists are filtered by the user's scope in the service, and creates check the parent record (p.3) | `S3-SEC-11` |
| Authentication | Validate the IdP's JWT access tokens with a maintained library; DRF's built-in Basic and Token schemes are used only over HTTPS and only where D-18 allows them `[Backend-Standards/Development/Django-Python/Django-REST-Framework/DRF Authentication.pdf, pp.4–6]`; Simple JWT is listed as a third-party package (p.13) and needs a D-18 record if the backend issues tokens itself. Access-token lifetime ≤ 60 minutes | `S3-IAM-02`, `S3-IAM-04` |
| Serializers | **Explicit `fields`** on every `ModelSerializer`; never `fields = "__all__"` or `exclude`, which expose new columns automatically `[Backend-Standards/Development/Django-Python/Django-REST-Framework/DRF Serializers.pdf, p.14]`; server-set fields in `read_only_fields` (p.15); separate input and output serializers; input serializers reject unknown fields (a base serializer that compares `initial_data` keys with declared fields; industry practice). Field-level checks in `validate_<field>` methods (pp.5–6) | `S3-SEC-07`, `S3-SEC-13`, `S3-API-07` |
| Rate limits | `DEFAULT_THROTTLE_CLASSES` and `DEFAULT_THROTTLE_RATES` set to the ICTA defaults (not the documentation's example rates); `ScopedRateThrottle` for sign-in, OTP and uploads `[Backend-Standards/Development/Django-Python/Django-REST-Framework/DRF Throttling.pdf, pp.2, 6]`. Behind a proxy, set `NUM_PROXIES` so the client IP is not taken from a spoofable `X-Forwarded-For` (p.3); use a shared cache so limits hold across processes | `S3-SEC-16`, `S3-SEC-17`, `S3-API-12` |
| Errors | A custom `EXCEPTION_HANDLER` that renders Problem Details with the ICTA members; `DEBUG = False` so Django's technical error pages are never shown | `S3-API-09`, `S3-SEC-21` |
| Logging | `LOGGING` writes JSON to standard output; sensitive values are filtered out of error reports, and error reports are **not** sent by e-mail, because log records and stack traces can contain sensitive information `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Logging.pdf, p.2]` | `S3-OPS-02`, `S3-OPS-04` |
| Uploads | Request and upload size limits set (Django's `DATA_UPLOAD_MAX_*` and `FILE_UPLOAD_MAX_MEMORY_SIZE` settings; industry practice); files read with `chunks()` so large files do not exhaust memory, and the upload handlers reviewed `[Backend-Standards/Development/Django-Python/Django-Security/Django File Uploads.pdf, pp.2, 4]`; files stored outside the web root with generated names and scanned before use | `S3-SEC-09`, `S3-SEC-16` |
| Passwords (only with a D-18 local-account record) | `Argon2PasswordHasher` first in `PASSWORD_HASHERS`, with the password validators on `[Backend-Standards/Development/Django-Python/Django-Security/Django Password Management.pdf, pp.1–2]` | `S3-SEC-28` |
| Admin | Off in the API service if not needed. If kept: a non-default URL, internal network only, MFA through the IdP `[Backend-Standards/Development/Django-Python/Django-Security/OWASP Django Security Cheat Sheet.md §"Admin panel URL"]` | `S3-SEC-12`, `S3-IAM-09` |
| CSRF | Token-authenticated APIs do not use cookies, so CSRF does not apply; if session authentication is used for a first-party browser client, CSRF protection stays on and `csrf_exempt` is never used on such views `[Backend-Standards/Development/Django-Python/Django-Security/Django CSRF Protection.pdf, p.2]` | `S3-SEC-20` |
| Cookies (if any) | `SESSION_COOKIE_SECURE` and `CSRF_COOKIE_SECURE` on `[Backend-Standards/Development/Django-Python/Django-Security/Django Deployment Checklist.pdf, p.3]` | `S3-SEC-20` |

#### 5.3.6 Testing

| Level | Tool and rule | Target |
|---|---|---|
| Unit | **pytest** with **pytest-django**; `DJANGO_SETTINGS_MODULE` set to the test settings `[Backend-Standards/Development/Django-Python/Django-Quality-and-Release/pytest-django.pdf, p.1]`; services and permission classes tested without HTTP | ≥ 80% lines of `services/`, `domain.py`, `permissions.py` |
| API | DRF's `APIClient` and `APIRequestFactory`, with `force_authenticate` for role switching `[Backend-Standards/Development/Django-Python/Django-REST-Framework/DRF Testing.pdf, pp.1–2]`; every route: 401, 403 per wrong role, other-user object, unknown field, oversized body | Every OpenAPI operation |
| Database | Tests that touch the database are marked `django_db` (pytest-django p.3); run against the real engine in a container, with procedures tested in tSQLt or pgTAP (§4.11); Django's `TestCase` wraps each test in a transaction for isolation `[Backend-Standards/Development/Django-Python/Django-Quality-and-Release/Django Testing Overview.pdf, p.1]` | Every repository method |
| Layout | `src` layout and `--import-mode=importlib`, as pytest recommends `[Backend-Standards/Development/Django-Python/Django-Quality-and-Release/pytest Good Integration Practices.pdf, p.3]` | — |
| Coverage gate | `coverage` (or `pytest-cov`) with `fail_under = 80` on the domain and service code (industry practice) | 80 |
| Deployment check | `manage.py check --deploy --fail-level WARNING` against production settings | No warnings |

#### 5.3.7 Static analysis and lint configuration

**Ruff** (`pyproject.toml`). Ruff's documentation gives a default configuration with `line-length = 88`, `target-version`, a `[tool.ruff.lint]` table with `select = ["E4", "E7", "E9", "F"]`, and a `[tool.ruff.format]` table with `quote-style = "double"` `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/Ruff Configuration.pdf, pp.2–3]`, and shows how to add rule sets with `extend-select` (p.4). This file keeps the format settings, sets the target to Python 3.14, and extends the rules with security (`S`, flake8-bandit), bugbear (`B`), Django (`DJ`), imports (`I`), complexity (`C90`), pylint statement counts (`PLR`) and upgrades (`UP`):

```toml
[tool.ruff]
line-length = 88
target-version = "py314"

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F"]            # Ruff defaults (Ruff Configuration.pdf, p.2)
extend-select = [
  "B",    # bugbear: likely bugs (Ruff Configuration.pdf, p.4)
  "S",    # flake8-bandit: security (S608 SQL built from strings, S105 hard-coded passwords, S311 random)
  "DJ",   # flake8-django: e.g. DJ001 null on string fields, model __str__
  "I",    # import order (replaces isort, Django Coding Style.pdf, p.2)
  "C90",  # mccabe complexity
  "PLR",  # pylint refactor: too many statements, branches, arguments
  "UP",   # pyupgrade to the target version
]

[tool.ruff.lint.mccabe]
max-complexity = 10

[tool.ruff.lint.per-file-ignores]
"**/tests/**" = ["S101"]                    # assert is allowed in tests

[tool.ruff.format]
quote-style = "double"
```

CI runs `ruff check` and `ruff format --check`. The rule codes after the defaults and `B` are this file's choice (industry practice); confirm each code against the Ruff rule list for the pinned version. **Type check** with mypy and `django-stubs` and `djangorestframework-stubs`, `strict = true` for new apps (industry practice, §3.4). **SAST** with Python and Django rules (Bandit through Ruff's `S` rules, plus Semgrep or CodeQL), as the OWASP DRF cheat sheet recommends `[Backend-Standards/Development/Django-Python/Django-Security/OWASP Django REST Framework Cheat Sheet.md §"SAST Tools"]`. **Dependencies**: `pip-audit` and hash-pinned installs (§4.7), with a process for updating Django and DRF (§"Updating Django and DRF and Having a Process for Updating Dependencies").

#### 5.3.8 Performance budgets

| Budget | Value | How it is checked |
|---|---|---|
| API latency | As P3 §14.3: reads p95 ≤ 300 ms, p99 ≤ 800 ms; writes p95 ≤ 1 s | k6 (D-26) |
| Queries per request | No N+1; a test asserts the query count on list endpoints (`assertNumQueries`; industry practice) | Tests |
| Database connections | Persistent connections (`CONN_MAX_AGE`) or a pooler, sized against the database's limits `[Backend-Standards/Development/Django-Python/Django-Quality-and-Release/Django Performance and Optimization.pdf, p.3]`; `[Backend-Standards/Development/Django-Python/Django-Security/Django Deployment Checklist.pdf, p.3]` | Load test |
| Profiling | Profile before optimising; follow Django's optimisation guide `[Backend-Standards/Development/Django-Python/Django-Quality-and-Release/Django Performance and Optimization.pdf, p.1]` | Perf test report |
| Workers | Gunicorn workers sized from CPU and load test; long work moved to background jobs | Load and soak test |

#### 5.3.9 Accessibility

As §4.9. Django's translation framework holds English and Kiswahili messages for errors, e-mails and SMS (`gettext`, `LocaleMiddleware`) `[Backend-Standards/Development/Django-Python/Django-Architecture/Django Internationalization.pdf, p.1]`; generated PDFs are tagged; e-mail templates are semantic HTML with text alternatives.

#### 5.3.10 Build, signing and release

1. Install from hash-pinned requirements or `uv.lock` in a builder stage; `pip-audit` gate (§4.7).
2. Runtime image from a minimal, pinned Python 3.14 base; **non-root**; read-only root file system; no compilers; `collectstatic` run at build time, not at start (`S3-ARC-05`, `S3-ARC-06`).
3. `manage.py check --deploy` must pass against the production settings in the pipeline.
4. CycloneDX SBOM (`cyclonedx-py`) → image signed → SLSA provenance → private registry (P3 §17 step 6).
5. Deployment: database migrations (SQL or reviewed Django migrations) by the pipeline login, then traffic switch; the **same signed image** goes through test, UAT and production (`S3-SSC-09`).

#### 5.3.11 Upgrade policy and support windows

- Django: every **LTS** release gets security fixes for three years; from Django 2028 there are no separate LTS releases and every feature release gets three years (one of mainstream support, then two of security and data-loss fixes) `[Backend-Standards/Development/Django-Python/Django-Quality-and-Release/Django Release Process (LTS policy).pdf, p.1]`. Current position (§3.2): 6.1 is supported to **December 2027**; **6.2 LTS** arrives in **April 2027** and is supported to **April 2030** `[Backend-Standards/Development/Django-Python/Django-Quality-and-Release/Django Download and Supported Versions.pdf, p.2]`. **Plan the move from 6.1 to 6.2 LTS between April and December 2027.**
- From **Django 2028**, versions are numbered by year, a feature release ships every January, and **each release is supported for three years** (p.2). Re-check this policy at each project start and update this section when the first YYYY release ships.
- DRF: upgrade together with Django; check its supported Django range first.
- Python: stay on a version the pinned Django supports and that python.org still patches; move off 3.14 before its end of life (2030-10) `[Backend-Standards/Development/Django-Python/Python-Language-and-Style/Python Versions and Support Status.pdf, pp.1–2]`.
- Security releases (such as 6.1.4 on 2 Dec 2026) are applied within `S3-SEC-04`'s times.

---

## 6. CI pipeline gates per framework

The pipeline follows P3 §17 steps 1–8. Each gate below **fails the build** unless marked "report". Gates run on every pull request; signing and provenance run on `main` builds. Map each gate to its NIST SSDF practice once, in D-10 (P3 §17).

| P3 §17 step | Gate | Laravel | Node.js (NestJS / Express) | Django |
|---|---|---|---|---|
| 1 | Install from lockfile | `composer install --no-dev --prefer-dist` (`composer validate --strict` first) | `npm ci --ignore-scripts` | `pip install --require-hashes -r requirements.txt` or `uv sync --locked` |
| 2 | Format | `pint --test` | `prettier --check .` | `ruff format --check` |
| 2 | Lint | (Pint covers style) | `eslint .` with §5.2.7 config, `--max-warnings 0` | `ruff check` with §5.3.7 config |
| 2 | Type check | PHPStan + Larastan, level ≥ 8 (§5.1.7) | `tsc --noEmit` | mypy with Django stubs (§5.3.7) |
| 2 | D-12 header check | Header script on changed `.php` and `.sql` | Header script on changed `.ts` and `.sql` | Header script on changed `.py` and `.sql` |
| 2 | Secret scan | Secret scanner on the diff and build logs | same | same |
| 3 | Unit and feature tests, coverage gate | `php artisan test --coverage --min=80` | `vitest run --coverage` (thresholds 80) | `pytest --cov --cov-fail-under=80` |
| 3 | Database unit tests | tSQLt or pgTAP in a container | same | same |
| 3 | Integration tests | Testcontainers or service containers with the real engine | same | same |
| 3 | Framework checks | Route-list test: every API route has `auth` and an authorisation middleware or attribute (§5.1.5) | Route test: every handler declares an authorisation check (§5.2.5) | `manage.py check --deploy --fail-level WARNING`; URL-resolver test for permissions (§5.3.5) |
| 4 | Contract | Pact provider verification; Spectral lint; `oasdiff` breaking-change check against the last release; Schemathesis (or equivalent) against the running app | same | same |
| 5 | SAST | Semgrep or CodeQL with PHP/Laravel rules + the SQL-concatenation and mass-assignment rules (§5.1.7) | Semgrep or CodeQL with JS/TS, Node and Express/NestJS rules + the SQL template-literal rule (§5.2.7) | Ruff `S` rules + Semgrep or CodeQL Python/Django rules |
| 5 | SCA | `composer audit` (fail on high and critical) | `npm audit --audit-level=high`; `npm audit signatures` | `pip-audit` |
| 5 | Licence | Licence check against the MCDA allow-list (D-49) | same | same |
| 5 | Container, IaC, policy-as-code | Image scan (fail on fixable high and critical); IaC scan; policy checks (non-root, read-only file system, no `latest` tags) | same | same |
| 6 | SBOM | CycloneDX from the built image and from `composer.lock` | CycloneDX (`@cyclonedx/cyclonedx-npm`) and from the image | CycloneDX (`cyclonedx-py`) and from the image |
| 6 | Sign and provenance | cosign (or HSM key) signature; SLSA Build L2+ provenance; push to the private registry | same | same |
| 7 | Deploy to test | GitOps; SQL migrations by the pipeline login; `php artisan optimize`; API/E2E, DAST baseline and perf smoke | GitOps; migrations; API/E2E, DAST and perf smoke | GitOps; migrations; `collectstatic` already in the image; API/E2E, DAST and perf smoke |
| 8 | Promote | The **same signed image digest** to UAT and production; admission control verifies the signature; D-36, CAB and DBA approvals recorded | same | same |

All tools are pinned in the lockfile or the pipeline image. The tool names for SAST, secret scanning, licence and image scanning are industry practice; the **gates** are required by P3 §17 and S3 (`S3-SSC-06`, `-07`, `-08`, `-10`, `-11`; `S3-SEC-04`, `-27`).

---

## 7. Code review checklist

Every pull request is reviewed by someone other than the author (`S3-SSC-06`); CODEOWNERS adds the DBA, Team Lead or Security lead where §4.1 requires. The reviewer ticks the common list and the framework list.

### 7.1 Common to all frameworks

- [ ] Change ID in the commit and in the D-12 change list of every changed module; header fields 1–11 present (§4.2)
- [ ] OpenAPI changed **first**; no unapproved breaking change (§5.x.4)
- [ ] Data access only through the repository and stored procedures, or under the approved D-18 deviation; **no SQL built from strings** (§4.4)
- [ ] Session information (`SessionUserId`, `CorrelationId`, `BatchRunId`) passed to every procedure call
- [ ] Authorisation declared on every new route **and** object-level check after loading the record (§4.12 B-2, B-3)
- [ ] Explicit request and response models; unknown fields rejected; no raw entities returned (B-4)
- [ ] Errors from the catalogue, rendered as Problem Details; no stack traces or internal details (§4.5)
- [ ] Logs structured; no personal data, tokens or secrets; security events logged (§4.5)
- [ ] Outbound calls have timeouts, retries only when idempotent, and response validation (B-7)
- [ ] No hard-coded values without a D-14 reference (§4.10)
- [ ] New dependency justified, licence checked, lockfile updated (§4.7)
- [ ] Tests added: unit, role switching, error cases; test IDs in names (§4.11)
- [ ] Classes and functions within the size thresholds, or a reason given (§4.2)
- [ ] User-facing messages in English and Kiswahili catalogues (§4.8)

### 7.2 Laravel

- [ ] Controller is thin: `#[Authorize]`/policy → FormRequest → Action → Resource
- [ ] FormRequest has `#[FailOnUnknownFields]` (or the global setting is on); `$request->validated()` used, never `all()`
- [ ] No `$guarded = []`, `Model::unguard()`, `forceFill()` on input; no `DB::raw`/`whereRaw` with interpolation
- [ ] `env()` only inside `config/`; nothing reads `.env` at runtime
- [ ] Queued jobs with personal data implement `ShouldBeEncrypted`
- [ ] Sanctum `expiration` unchanged at ≤ 60 minutes; new rate limiters keyed by client and user
- [ ] PHPStan level holds; no new baseline entries

### 7.3 Node.js

- [ ] **[Nest]** New handler declares an authorisation check; any `@Can.Anyone()` justified; DTO or strict schema with `whitelist`/`forbidNonWhitelisted` in force
- [ ] **[Express]** Route has authentication, authorisation and validation middleware in the right order
- [ ] No floating promises, `any`, `eval`, `new Function`, or `child_process.exec` on input
- [ ] No template literals in SQL calls; parameters in the values array
- [ ] No recursive merge of request bodies (prototype pollution); no unbounded regular expressions on input
- [ ] No CPU-heavy or synchronous work on the request path
- [ ] No security behaviour switched on `NODE_ENV`; new settings added to the configuration schema
- [ ] Logger redaction list covers any new sensitive field

### 7.4 Django

- [ ] View has explicit permission classes beyond the default, or is on the reviewed public list
- [ ] Object permission checked for detail views; list querysets filtered by scope; creates check the parent
- [ ] Serializer lists `fields` explicitly (no `__all__`, no `exclude`); server-set fields read-only; separate input and output serializers
- [ ] No f-strings, `%` or `.format()` in SQL; `cursor.execute` with a parameter list
- [ ] Side effects in `transaction.on_commit()`
- [ ] Settings read from the environment; `check --deploy` still clean
- [ ] Migrations reviewed with `sqlmigrate`; reversible

---

## 8. Evidence the code must produce

| D-document | What the code and pipeline produce | Where it is kept |
|---|---|---|
| **D-12** Code module headers and change control lists | The header on every module (§4.2); the header-check report from each pipeline run; a module register generated from the headers (name, purpose, author, last change ID) | Repository; pipeline artefacts; D-12 Module Register |
| **D-14** Hard-coding approval record | The register entry referenced next to each approved constant (`// D-14: HC-007`); a search report of all `D-14:` references to reconcile with the register at each release | D-14 Register; release evidence |
| **D-15** Unit test documentation and results | Test reports (JUnit XML) and coverage reports from §6 step 3, per build, with test IDs; DB-unit (tSQLt/pgTAP) results | Pipeline artefacts; D-15 Results Log |
| **D-03** Requirements (traceability) | Every test name or docstring carries its requirement ID; every D-12 header carries its requirement IDs; a script builds the requirement → module → test matrix from them, which feeds the D-24 traceability matrix | D-24 Matrix (built from D-03 IDs) |
| D-10 Security and privacy verification | SAST, SCA, secret-scan, image-scan and DAST reports; role-switching test results; `check --deploy` output (Django); ASVS mapping | D-10 Scans; D-10 Role Tests |
| D-18 Decision log | The "Backend stack" and "Data access" ADRs (§3.3); any approved deviations (for example a framework example rate limit kept for a reason) | `docs/adr/`; D-18 |
| D-49 and supply chain | CycloneDX SBOMs, signatures and provenance for each release; licence report | Private registry; D-49 |

The CI pipeline keeps these artefacts for at least the life of the release they belong to (industry practice; the records retention schedule in D-20 sets the final period).

---

## 9. Code-level Definition of Done

This list feeds **P3 §21.1** (story / pull request). A change is not "done" at code level until every box is ticked; P3 §21.1 then adds the documentation, migration and privacy items, and P3 §21.2 the release-candidate items.

- [ ] Requirement and change IDs in the commit, the D-12 change list and the test names (§4.2, §8)
- [ ] OpenAPI updated before the code; Spectral and `oasdiff` green; contract tests pass (§6 step 4)
- [ ] Data access through the repository and stored procedures with session parameters, or under the approved D-18 deviation (§4.4)
- [ ] Deny-by-default holds: the route-authorisation test passes; object-level checks tested by role switching (§4.12, §5.x.5)
- [ ] Request validation rejects unknown fields; responses use explicit models (§4.12 B-4)
- [ ] Errors are Problem Details with ICTA codes; no technical details leak (§4.5)
- [ ] Logs are structured JSON with the ICTA fields; no personal data or secrets; security events covered by a test (§4.5, §4.11)
- [ ] Format, lint, type check and SAST clean with no new suppressions or baseline entries without a review note (§5.x.7)
- [ ] Unit coverage of domain and application code ≥ 80%; DB-unit and integration tests pass (§4.11)
- [ ] No new critical or high dependency vulnerabilities; lockfile committed; licence allowed (§4.7)
- [ ] No unapproved hard-coding; any constant has a D-14 reference (§4.10)
- [ ] English and Kiswahili messages added for any new user-facing text (§4.8)
- [ ] The framework checklist in §7.2, §7.3 or §7.4 is complete

---

## 10. Common mistakes

| Mistake | Why it matters | Fix |
|---|---|---|
| Using the ORM for all data access "because the framework does" without a D-18 record | Breaks Annex 9 (Std p.141) without the approval and compensating controls P3 §5 requires | Stored procedures behind a repository (§4.4), or record the ORM deviation with the DBA (§3.3) |
| Building SQL with string concatenation, template literals or f-strings "just for the column name" or a filter | SQL injection (`S3-SEC-06`); column names cannot be bound | Allow-list column names in code; bind every value; SAST rule (§5.x.7) |
| Leaving Sanctum tokens at the default (never expire) | Breaks the 1-hour rule (`S3-IAM-04`) | `expiration` ≤ 60 and daily pruning (§5.1.5) |
| Leaving DRF's default permission (`AllowAny`) or adding a NestJS `@Can.Anyone()` "for now" | Unauthenticated access to data (`S3-SEC-12`) | Deny-by-default setting plus the route test (§5.2.5, §5.3.5) |
| Checking the role but not the record (`isOfficer` but not "is this officer's county") | BOLA, the top API risk (`S3-SEC-11`) | Object-level check in the policy or service, plus the session user in the procedure |
| Returning models or `fields = "__all__"` serializers | New columns leak automatically (`S3-SEC-13`) | Resources, response DTOs and explicit serializer fields |
| Relying on `NODE_ENV` or `APP_DEBUG` to hide stack traces | One wrong variable exposes internals (`S3-SEC-21`) | One global Problem Details handler that never prints stack traces (§4.5) |
| Copying the documentation's example rate limits | Limits that do not match ICTA defaults [ERP Annex 3 §3.2.4, p.39] | Configure the ICTA defaults per key and per user (§2) |
| Logging the whole request body or the `Authorization` header to debug an issue | Personal data and tokens in logs (`S3-OPS-04`); a DPA breach risk | Log IDs and field names only; redaction lists; a test for redaction |
| Committing `.env`, secrets in `settings.py`, or secrets in CI logs | Secret exposure (`S3-SEC-27`) | Secrets manager; secret scanning; start-up validation (§4.6) |
| `npm install` in CI, or installing without hashes in Python | Builds are not reproducible; a compromised package can slip in (`S3-SSC-11`) | `npm ci --ignore-scripts`; `--require-hashes` or `uv sync --locked`; `composer install` from the lock (§4.7) |
| Caching authenticated responses by URL | One user's data served to another | Cache below the authorisation check, or per user (§5.2.3, §5.3.3) |
| Staying on a framework major past its security end date | Unpatched vulnerabilities (`S3-SSC-12`) | Upgrade calendar from §3.2; plan Laravel yearly and the Django 6.2 LTS move in 2027 |
| Pint's documentation workflow that commits fixes back to the branch | Pipeline write access to protected branches (`S3-SSC-05`) | Run `pint --test` and fail instead (§5.1.7) |
| Turning PHPStan, ESLint or Ruff warnings off globally to get a green build | Hides defects and security findings | Fix, or a reviewed inline suppression with a reason; baselines only shrink |

---

## 11. References

**Governing and parent documents (local)**

- `Systems & Applications Standard 2023.pdf`: ICTA.6.003:2023, especially 6.3.1 (pp.13–27), Annex 8 (pp.131–133) and Annex 9 (pp.134–147)
- `Information Security Standard 2023.pdf`; `Government Interoperability Framework GIF 2025.pdf`; `Government Enterprise Architecture GEA 2025.pdf`
- `ICTA-Systems-Applications-Playbook.md` (master: §5 Annex 9, §6 module header, §7 modern stacks)
- `PLAYBOOK-3-Web-Backend.md` (category playbook) and `PLAYBOOK-3S-Web-Backend-Standards.md` (requirement IDs `S3-…`)
- `PLAYBOOK-2D-Web-Frontend-Development.md` (shared TypeScript lint base)
- `Kenya-Standards/` (keys in master §4.10.1)
- `Backend-Standards/SOURCES.md` (list of every downloaded source, with links)

**Laravel (PHP)**, local folder `Backend-Standards/Development/Laravel-PHP/`

- `Laravel-Architecture/` (configuration, structure, container, controllers, validation, errors, context, http-client, eloquent, eloquent-resources, queries, queues, scheduling, routing, events, cache); `Laravel-Security/` (authorization, sanctum, encryption, hashing, rate-limiting, OWASP Laravel and PHP Configuration cheat sheets); `Laravel-Quality-and-Release/` (releases, upgrade, pint, testing, http-tests, database-testing, mocking, deployment, octane, horizon); `PHP-Language-and-Style/` (PSR-1, PSR-4, PER Coding Style, PHPStan rule levels, Larastan README, PHP supported versions)
- Official: [Laravel 13.x documentation](https://laravel.com/docs/13.x) · [Laravel support policy](https://laravel.com/docs/13.x/releases#support-policy) · [PHP supported versions](https://www.php.net/supported-versions.php) · [PHP-FIG PER Coding Style](https://www.php-fig.org/per/coding-style/) · [PHPStan rule levels](https://phpstan.org/user-guide/rule-levels) · [Larastan](https://github.com/larastan/larastan) · [Pest](https://pestphp.com/)

**Node.js (Express and NestJS)**, local folder `Backend-Standards/Development/Nodejs/`

- `Nodejs-Core/` (releases, security best practices, permission model, event loop, development vs production, errors, ESM, test runner, Node Best Practices); `Nodejs-Security/` (OWASP Node.js, NPM and Prototype Pollution cheat sheets; Node.js security policy); `Express/` (security, performance, error handling); `NestJS/` (23 v12 pages); `TypeScript-Lint-and-Dependencies/` (TSConfig strict options, Google TypeScript style, typescript-eslint shared configs, ESLint config files, Prettier, `npm ci`, `npm audit`)
- Official: [Node.js releases](https://nodejs.org/en/about/previous-releases) · [Node.js security best practices](https://nodejs.org/en/learn/getting-started/security-best-practices) · [Express security best practices](https://expressjs.com/en/advanced/best-practice-security.html) · [NestJS documentation](https://docs.nestjs.com/) · [NestJS releases](https://github.com/nestjs/nest/releases) · [typescript-eslint shared configs](https://typescript-eslint.io/users/configs) · [npm ci](https://docs.npmjs.com/cli/commands/npm-ci)

**Django and DRF (Python)**, local folder `Backend-Standards/Development/Django-Python/`

- `Python-Language-and-Style/` (PEP 8, PEP 257, PEP 484, Google Python style, Ruff configuration, pyproject.toml, `secrets`, Python versions); `Django-Architecture/` (settings, transactions, database optimisation, migrations, logging, caching, i18n, async, coding style, design philosophies, reusable apps); `Django-Security/` (deployment checklist, security overview, SecurityMiddleware, passwords, CSRF, file uploads, authentication, OWASP Django and DRF cheat sheets); `Django-Quality-and-Release/` (supported versions, release process, testing, pytest-django, pytest practices, performance, ASGI deployment); `Django-REST-Framework/` (authentication, permissions, serializers, throttling, versioning, testing)
- Official: [Django downloads and supported versions](https://www.djangoproject.com/download/) · [Django 6.1.4 release notes](https://docs.djangoproject.com/en/6.1/releases/6.1.4/) · [Django deployment checklist](https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/) · [Django REST framework](https://www.django-rest-framework.org/) · [Python versions](https://devguide.python.org/versions/) · [Ruff configuration](https://docs.astral.sh/ruff/configuration/)

**Cross-cutting (industry practice, not downloaded)**: [OpenTelemetry language SDKs](https://opentelemetry.io/docs/languages/) · [CycloneDX tools](https://cyclonedx.org/tool-center/) · [Sigstore cosign](https://docs.sigstore.dev/) · [Semgrep rules](https://semgrep.dev/explore) · [Testcontainers](https://testcontainers.com/)

**Certifications.** There is **no official vendor certification** for Laravel, Express, NestJS or Django; NestJS and Meta courses give certificates of completion, which are not certifications. OpenJS retired JSNAD on 30 Sep 2025 and JSNSD registration has ended. For framework-specific options and their costs (for example the paid certificates.dev Laravel exam at US$378 and Zend PHP at US$200), see `Certifications/Backend-Certifications.md` Part 2; P3 §24 covers role certifications.
