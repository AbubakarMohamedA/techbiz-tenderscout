# Playbook GEO-D: Geospatial Development (shared set)

**How the code of any government system that stores, serves or draws spatial data is written in PostGIS, GeoServer and MapLibre, under ICTA.6.003:2023, whichever category the system belongs to**

| | |
|---|---|
| **Category** | **None: a shared set.** Geospatial is not a category (master playbook, "Shared geospatial set"; `HANDOVER.md` §3 item 1). This file applies to the spatial code of **any** category: a map screen in a mobile app (1) or web frontend (2), spatial tables and map services in a backend (3) or full-stack system (4), map views in a desktop tool (5), asset locations in an ERP (6), spatial marts and map dashboards in data and analytics (7). §1.2 says where it plugs into each category's development playbook |
| **Sits under** | The project's **category playbook** (`PLAYBOOK-1-…` to `PLAYBOOK-7-…`), which decides *what* is delivered and *when* (Gate 0, D-documents, CI/CD, release), and [`PLAYBOOK-GEO-S-Geospatial-Standards.md`](PLAYBOOK-GEO-S-Geospatial-Standards.md), which decides *which geospatial rules the data, services and maps must meet* (requirement IDs `GEO-…`). **This file decides how the spatial code is written.** It is read **alongside** the category's own development playbook (`PLAYBOOK-nD-…`), not instead of it |
| **Frameworks covered** | **PostGIS 3.7.x** (3.7.0; release notes dated 2026-10-29) on **PostgreSQL 18 or 19** (PostGIS 3.7 supports PostgreSQL 14–19). **GeoServer 3.0.x stable** (3.0.2, October 2026) or **2.28.x maintenance** (2.28.6), on **Java 17 or 21** (OpenJDK LTS). **MapLibre GL JS 6.x** (6.21.0, 4 Dec 2026) for the web and desktop shells; **MapLibre Native Android 13.x** (13.7.1 is the latest confirmed, October 2026) and **MapLibre Native iOS 7.x** (ios-v7.1.0) for mobile; the **MapLibre Style Specification v8**. All checked on the web on **2026-12-09** (§3.2) |
| **Governing standard** | Government ICT Standard **ICTA.6.003:2023 Systems & Applications Standard**, Third Edition (`Systems & Applications Standard 2023.pdf`), especially 6.3.1.10(b) open standards (p.16), 7.0 Interoperability (p.39), Annex 8 (pp.131–133) and **Annex 9** (pp.134–147), as summarised in master §4 and §5 |
| **Sources** | `Geospatial-Standards/Development/` (`PostGIS/`, `GeoServer/`, `MapLibre/`) and `Geospatial-Standards/SOURCES.md` (section "Development/: geospatial stacks") |
| **Companion files** | `ICTA-Systems-Applications-Playbook.md` (master playbook) · the project's category playbook and its `nS` and `nD` files · `PLAYBOOK-GEO-S-Geospatial-Standards.md` (requirement IDs `GEO-…`; pre-release checklist for a map service, §5) · `PLAYBOOK-3D-Web-Backend-Development.md` (API, PostgreSQL and pipeline rules for the service in front of PostGIS) · `PLAYBOOK-2D-Web-Frontend-Development.md` (ESLint, CSP and accessibility rules for the page around a MapLibre map) · `PLAYBOOK-1D-Mobile-Development.md` (Kotlin and Swift rules for the app around MapLibre Native) · `PLAYBOOK-7D-Data-Analytics-Development.md` (dbt and SQLFluff rules when PostGIS is the warehouse) · `Information Security Standard 2023.pdf` · `Government Interoperability Framework GIF 2025.pdf` · `Government Enterprise Architecture GEA 2025.pdf` · `Kenya-Standards/` (master §4.10) · `Certifications/Geospatial-Certifications.md` |
| **Version** | 1.0, 2026-12-09. Synced with GEO-S v1.0 and with the category playbooks P1–P7 as they stand on 2026-12-09 (§1.3) |

> **Citation key.** *Std* = the Standard (PDF page = printed page). *Course* = the course PDF (PDF page). *GIF* = ICTA GIF:001:2025 Government Interoperability Framework, 3rd ed. (PDF page). *GEA* = ICTA GEA:001:2025 Government Digital Enterprise Architecture, 3rd ed. (printed page). *InfoSec* = Government ICT Standard ICTA-3.003:2023 Information Security (clause). The master playbook §4.9 explains how these three documents connect to the Standard. *Pn §m* = section m of the category playbook `PLAYBOOK-n-…`; *nD §m* = a section of the development playbook `PLAYBOOK-nD-…`; *GEO-S §m* = a section of `PLAYBOOK-GEO-S-Geospatial-Standards.md`. **Kenyan keys** (citations in square brackets, for example `[DPA s.43, p.29]`, one document per bracket) use the keys defined in master playbook **§4.10.1**, which also gives each file's path under `Kenya-Standards/`. Those pages are PDF pages; Acts are cited by section (s.), regulations by regulation (r.):

> | Key | Document | Key | Document |
> |---|---|---|---|
> | DPA | Data Protection Act 2019 | DPGR | Data Protection (General) Regulations 2021 |
> | GN-ET | ODPC Guidance Note on Emerging Technologies (Nov 2026): defines **geolocation data** | GN-PET | ODPC Guidance Notes on Privacy-Enhancing Technologies (Nov 2026): location re-identification risk |
> | GN-DPIA / GN-CON / GN-CHD / GN-XB | ODPC guidance notes: DPIA, Consent, Children's Data, Cross-border Transfers | DSC | ODPC Data Sharing Code 2025 (scanned) |
> | CMCA | Computer Misuse and Cybercrimes Act 2018 | CLOUD | ICTA-8.003:2023 Cloud Computing Standard |
> | ERP | ICTA.6.1.001:2026 ERP Systems Standard (Annexes 3 and 4 adopted for all government APIs and reference data) | KS2952 | KS 2952-1/-2:2022 Accessibility of ICT products and services |
> | ATI / ATI-R | Access to Information Act 2016 / (General) Regulations 2023 | ERM / ERMS | ICTA Electronic Records and Data Management Standard / ERMS Standard |

> **Local framework files** are cited by their path from the project root plus the **physical PDF page** (as `pdftotext -f N -l N` counts it), or the Markdown section heading, in the form confirmed by the user on 2026-12-04 (`HANDOVER.md` §6.2). Inside §2–§10 one folder prefix is shortened, as the D4, D5 and D7 files do: **`GSD/`** means `Geospatial-Standards/Development/`. For example `[GSD/GeoServer/GeoServer - Security.md §"Layer security"]` means `Geospatial-Standards/Development/GeoServer/GeoServer - Security.md`. §11.2 lists every file in full. **Requirement IDs** such as `GEO-CRS-01` are defined in GEO-S §4; IDs such as `S3-SEC-16` in the category `nS` files.

**Must / shall** means required. **Should** means guideline: a departure needs a recorded decision (D-17 or D-18).

---

## Contents

1. [Purpose and scope](#1-purpose-and-scope)
2. [Order of authority](#2-order-of-authority)
3. [Choosing among the frameworks](#3-choosing-among-the-frameworks)
4. [Rules common to all frameworks](#4-rules-common-to-all-frameworks)
5. [Framework rules](#5-framework-rules)
6. [CI gates per framework](#6-ci-gates-per-framework)
7. [Code review checklist per framework](#7-code-review-checklist-per-framework)
8. [Evidence](#8-evidence)
9. [Code-level Definition of Done](#9-code-level-definition-of-done)
10. [Common mistakes](#10-common-mistakes)
11. [References](#11-references)

---

## 1. Purpose and scope

### 1.1 Place in the reading order

The kit's four-document reading order (master playbook, "Reading order") does not change. A project that uses spatial data reads GEO-S in step 3 and **this file in step 4**, after its own category development playbook:

| Order | Document | It answers |
|---|---|---|
| 1 | `ICTA-Systems-Applications-Playbook.md` | What the Kenyan government requires overall, including the "Shared geospatial set" paragraph, Annex 9 (§5) and the D-12 module header (§6) |
| 2 | The category playbook (`PLAYBOOK-n-…`) | How this kind of system is delivered: gates, contract, CI/CD, release, D-documents |
| 3 | The category standards playbook (`PLAYBOOK-nS-…`), then `PLAYBOOK-GEO-S-Geospatial-Standards.md` | Which external rules the product must meet; GEO-S adds the spatial rules (`GEO-…`) |
| 4 | The category development playbook (`PLAYBOOK-nD-…`), then **this file** | How the code is written; this file adds the rules for PostGIS, GeoServer and MapLibre |

Development of spatial code starts only after all of them are read.

**What "code" means here.** The spatial code is: SQL migrations, views and functions that create and query PostGIS tables; GeoServer configuration (workspaces, stores, layers, styles, security rule files, service settings and the container image), held as files in Git and deployed by a pipeline, never edited by hand in production; MapLibre style documents (JSON) and the TypeScript, Kotlin or Swift code that creates and controls a map. All of it is reviewed, tested and released like any other code (the category playbook's CI/CD section).

**How it relates to the other files.**
- **The category playbook** sets the delivery rules. This file links to them by section and does not repeat them.
- **GEO-S** sets the requirements. Every framework rule here that enforces one names its ID, for example "this check constraint enforces `GEO-FMT-01`", so a reviewer can trace code to requirement and requirement to evidence (§8). GEO-S §6 already says which category sections each domain feeds.
- **The category development playbook** sets the language-level rules (TypeScript lint, Kotlin and Swift style, Python, the backend framework). This file adds only what is spatial and links to the rest.
- **The master playbook** sets Annex 9 (master §5) and the D-12 header (master §6); §3 and §4.2 apply them to these three stacks.

### 1.2 Where this file plugs into each category

| Category | The spatial parts this file covers | Read with | Usual stacks from this file |
|---|---|---|---|
| 1 Mobile | The map screen, offline map packs, the user-location feature | `PLAYBOOK-1D-Mobile-Development.md` (Kotlin, Swift, Flutter); P1 §10–§13 | **MapLibre Native** Android or iOS (§5.3); data from the backend's OGC API or vector tiles |
| 2 Web frontend | The map component and its accessible alternative | `PLAYBOOK-2D-Web-Frontend-Development.md` (React/Next.js, Vue, Angular); P2 §10–§13 | **MapLibre GL JS** inside the framework component (§5.3) |
| 3 Web backend | Spatial tables, spatial queries in the API, map and feature services | `PLAYBOOK-3D-Web-Backend-Development.md` (Laravel, Node.js, Django); P3 §6, §7, §12, §17 | **PostGIS** (§5.1) and **GeoServer** (§5.2) |
| 4 Full stack | All three tiers, plus the contract between them | `PLAYBOOK-4D-Full-Stack-Development.md`; P4 §8, §10, §17 | All three |
| 5 Desktop | A map view inside the desktop shell; offline GeoPackage use | `PLAYBOOK-5D-Desktop-Development.md`; P5 §6, §7, §15 | **MapLibre GL JS** inside Electron or Tauri webviews (§5.3); Avalonia has no MapLibre binding in the kit (§3.4) |
| 6 ERP | Asset, site and delivery locations shown or captured outside the ERP | `PLAYBOOK-6D-ERP-Development.md`; P6 §12 (integrations) | PostGIS and GeoServer in the **integration layer**, never inside the ERP core (P6's configure-before-customise rule) |
| 7 Data and analytics | Spatial marts, boundary joins, map dashboards, open spatial data releases | `PLAYBOOK-7D-Data-Analytics-Development.md`; P7 §17 | **PostGIS** as the warehouse extension, with dbt (§5.1); GeoServer or OGC API for publication (§5.2); MapLibre for public map pages |

**Out of scope:** the delivery process (the category playbook); the requirements themselves (GEO-S); desktop GIS analysis done by staff in QGIS or similar tools (an end-user tool, not delivered code); cadastral survey computation (licensed surveyors only; GEO-S §1); and other spatial servers or clients (MapServer, pygeoapi, OpenLayers, Leaflet). Those may be used with a D-18 record; the GEO-S requirements still apply to them in full.

### 1.3 Sync with the category playbooks

Checked on 2026-12-09. The category playbooks mention the geospatial set in their References (P1–P4, P7), in P7 §17 and in the GISP certification rows; none sets a geospatial coding rule, so nothing in them conflicts with this file. The rules here follow the kit's existing pins: PostgreSQL 18 or 19 as in 7D §3.2; ASVS 5.0.0 Level 2 for every map service (GEO-S §4.7, `S3-SEC-02`); OpenAPI 3.1 as the contract (`S3-API-01`, `GEO-SVC-04`); WCAG 2.2 AA (`S2-A11Y-01`, `GEO-A11Y` rows); TLS 1.3 between MCDAs (GIF p.40). The CI gates in §6 are each category's own pipeline stages with spatial checks added, not a separate pipeline.

---

## 2. Order of authority

When two sources disagree, follow this order, highest first. The higher source wins. A departure from any of them needs a decision record: **D-17** for client-side logic (a map drawn in the browser or app is client-side code by definition; master §7 item 2), **D-18** for coding-standards, platform and architecture deviations.

1. **The Standard and the ICTA documents:** ICTA.6.003:2023 (Annex 9 is the coding rulebook, master §5), InfoSec ICTA-3.003:2023, GIF and GEA. GEA names KSDI standards "for all geospatial information" (GEA p.91) and a National Geospatial Reference Registry (GEA p.84); GEO-S §2 explains why GEO-S stands in for KSDI until a text is published.
2. **Kenyan law and regulator guidance** (master §4.10): the DPA (location data identifies a person), its Regulations, the ODPC guidance notes (GN-ET, GN-PET, GN-DPIA), CMCA, ATI and ATI-R, and the Survey Act for cadastral work.
3. **The category playbook** of the project, its `nS` and `nD` files, and **GEO-S**.
4. **Platform-owner rules:** for map services, the **OGC compliance programme** (TEAM Engine; GEO-S §5.1). For the mobile map, the **Google Play and App Store** rules on location permissions (`S1-STORE-08`). For tile and basemap providers, their terms of use.
5. **Official framework guidance:** the PostGIS manual and workshop, the GeoServer user manual, the MapLibre GL JS and MapLibre Native documentation and the MapLibre Style Specification.
6. **Community style guides:** SQLFluff defaults, the PostgreSQL wiki, the GeoServer and MapLibre example code.

**Framework guidance never overrides the Standard or Kenyan law.** It adds to them where it is stricter. Four examples from these stacks:
- The PostGIS workshop's security chapter shows `trust` authentication for local connections, MD5 passwords and a Blowfish cipher from `pgcrypto` `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - security.pdf, p.3]`; `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - security.pdf, p.5]`. The kit requires database hardening, TLS and current cryptography (`S3-SEC-23`, `S3-SEC-26`; InfoSec 12), so the kit uses SCRAM-SHA-256, `hostssl` only, no `trust` lines and AES through a key held outside the database (§5.1.5). The workshop is used for its PostGIS role pattern, not for its crypto.
- GeoServer's default layer security "allows any anonymous user to read data from any layer" and its default service security "contains no rules and allows any anonymous user to access any operation of any service" `[GSD/GeoServer/GeoServer - Security.md §"Layer security"]`; `[GSD/GeoServer/GeoServer - Security.md §"OWS services"]`. InfoSec 10.4.7 requires authentication and authorisation of every party, and GEO-S sets a publication class for every service (GEO-S §3.1), so the kit starts every GeoServer from **deny by default** and opens only Public layers (§5.2.5).
- The MapLibre quick start loads the library from a public CDN with a semver range (`maplibre-gl@^6.3.0`) and a demo style from `demotiles.maplibre.org` `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS - docs index (install, CSP, workers).md §"Quickstart"]`. Government pages self-host the pinned package from the lockfile and use the MCDA's own tiles and styles (`S2-SEC-25`, `S2-SEC-26`, `GEO-SDI-06`, `GEO-SEC-10`), so no production page loads MapLibre or a style from a third-party host (§5.3.2, §5.3.5).
- GeoServer recommends enabling CORS so that JavaScript clients on other domains can call it `[GSD/GeoServer/GeoServer - Running in production.md §"Enable CORS"]`. GEO-S allows a wildcard only on Public, read-only services (`GEO-SEC-06`), so CORS is set per service class (§5.2.5).

> **Kenyan law is applied in full.** Where the Standard and an Act cover the same point, meet both; where they differ, meet the stricter, and record any real conflict in D-18 for the Head of ICT and the MCDA's legal adviser. GEO-S §2 and the category playbooks use the same order.

---

## 3. Choosing among the frameworks

### 3.1 Decision table

The three stacks are **tiers, not alternatives** (`Geospatial-Standards/SOURCES.md`, "Development/"): PostGIS stores and queries spatial data; GeoServer publishes it as OGC services; MapLibre draws it in browsers and apps. The real decisions are: **which spatial database** (PostGIS, or SQL Server spatial on the .NET stack), **whether a map server is needed at all** (or the backend API serves OGC API – Features and vector tiles itself), and **which map client** each front end uses.

Annex 9 states that "SQL and .Net are the standard development platforms" and that stored procedures are required for all database access (Std p.141, via master §5). **The SQL/.NET stack is the one that matches Annex 9**: for spatial data that means **SQL Server spatial types** behind a **.NET service** (D4), with the service publishing OGC API – Features itself. **Every stack in this file is a departure that needs a decision record** (`HANDOVER.md` §3 item 3): PostgreSQL with PostGIS in place of SQL Server is a short **D-18**; GeoServer (Java) is a **D-18** for platform; any map client is client-side code and needs a **D-17**. Data access through reviewed views and SQL functions rather than stored procedures alone is the **narrow D-18** of §3.3 item 2. The course leaves the language to the team as long as it is not inhibitive on integration and conforms to open standards (Course p.69); for spatial data the open OGC standards make that argument strong, but it is the argument a D-18 records, not a reason to skip it.

| Factor | PostGIS (on PostgreSQL) | GeoServer | MapLibre (GL JS and Native) |
|---|---|---|---|
| **Role** | Spatial types, indexes, validity, transformations and queries in the database | OGC services over that data: WMS, WFS, OGC API – Features, tiles (GeoWebCache) | Rendering vector and raster tiles and GeoJSON in the browser, desktop webview or mobile app |
| **Annex 9 position** (Std p.141) | **Departure, short D-18** for PostgreSQL in place of SQL Server; **narrow D-18** for views and functions (§3.3). The .NET alternative is SQL Server `geometry`/`geography` | **Departure, D-18** for platform (Java). The alternative is OGC API – Features served by the category's own backend (3D) | **D-17** for client-side code (always, whichever library); the alternative of server-rendered map images (WMS or OGC API – Maps) still needs a D-17 for any map interaction |
| **Team skills** (Std 6.3.1.20, p.19) | SQL: held by every MCDA DBA; PostGIS adds spatial functions and CRS knowledge (a GIS specialist, master §4.12) | Configuration more than code; Java and servlet-container operations for the platform team | TypeScript for web; Kotlin and Swift for mobile (1D); style JSON for cartography |
| **Platform reach** | Anywhere PostgreSQL runs: GoK private cloud, Kenyan Tier III data centres | Any Java 17/21 host or container | Any browser with **WebGL2** (required since v6) `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - v5-to-v6-migration-guide.md §"WebGL2 is now required"]`; Android and iOS |
| **Support window** (§3.2) | PostgreSQL 5 years per major (7D §3.2); PostGIS 3.7 supports PostgreSQL 14–19 | Stable and maintenance series; about a year of fixes per minor series (§3.2) | No LTS: fixes land on the latest minor only |
| **Licensing** | PostgreSQL Licence; PostGIS GPL-2.0 (industry practice; confirm in D-18). Using an unmodified extension in a database does not distribute it; a vendor that ships a modified PostGIS must meet the GPL | GPL-2.0 (industry practice; confirm in D-18) | **BSD-3-Clause** (GL JS) `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - mapbox-migration-guide.md §"Why migrate"]`; **BSD 2-Clause** (iOS) `[GSD/MapLibre/Native-Mobile/MapLibre Native iOS - guides (getting started, Info.plist keys, location privacy, offline, GeoJSON, tiles).md §"License"]`. **Mapbox GL JS v2 and later is proprietary** `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - mapbox-migration-guide.md §"Background: the fork"]` and is not used |
| **Kenyan hosting and residency** (GEA p.142; `GEO-SDI-06`) | Fully self-hosted in Kenya | Fully self-hosted in Kenya | The library is self-hosted; **tiles, styles, fonts (glyphs) and sprites must also be self-hosted** or come from a provider recorded in D-18 that receives no personal or Restricted data (`GEO-SEC-10`) |
| **Default use** | Whenever the system stores vector geometry or needs spatial queries | Only where WMS, WFS or many layers must be published to other agencies and desktop GIS; for one or two feature collections the backend's own OGC API is simpler | Whenever a map is drawn in the client |

**No licence fee** applies to any of the three (open source). Paid items that may arise: an optional "Certified OGC Compliant" trademark licence (GEO-S §5.1; not needed for a service the MCDA runs) and commercial tile or geocoding providers (record the quoted cost in D-49).

### 3.2 Versions pinned (checked 2026-12-09)

| Component | Version pinned | Support window | Source checked | Change since 2026-12-03 |
|---|---|---|---|---|
| PostGIS | **3.7.x**, latest patch (3.7.0; the release notes are dated 2026-10-29). Requires PostgreSQL **14–19**, GEOS **3.10+** (3.15+ for all features), PROJ **6.1+**; GDAL 3+ for `postgis_raster` | Each minor gets bug-fix releases while it is supported; the PostgreSQL/PostGIS support matrix was **not obtained** (§3.4). Stay on the newest minor that supports the PostgreSQL major in use | [PostGIS 3.7 release notes](https://postgis.net/docs/manual-3.7/release_notes.html); [PostGIS news](https://postgis.net/news/) | None after 2026-12-03 (`SOURCES.md` already pinned 3.7.0). Breaking change in 3.7: **`ST_MemCollect` aggregate removed**; `postgis_tiger_geocoder` and `address_standardizer` are no longer in the PostGIS source. The local Administration chapter still shows a `postgis-3.6` script path `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.6]`; the kit uses `CREATE EXTENSION`, so the path does not matter |
| PostgreSQL | **18.x** or **19.x**, the same pin as 7D §3.2 (19.0 released 19 Nov 2026) | 19 to 19 Nov 2031; 18 to 14 Nov 2030 (7D §3.2) | 7D §3.2 | None |
| GeoServer | **3.0.x stable** (3.0.2) for new work; **2.28.x maintenance** (2.28.6) only for an existing 2.28 installation during its upgrade window. 3.0.3 and 2.28.7 are scheduled for **2026-12-14**: apply them when published | Stable then maintenance, roughly six months each (GeoServer release schedule); 2.28.x needs **Java 17 minimum** `[GSD/GeoServer/GeoServer - Running in production.md §"Running on Java 17"]` | [GeoServer download](https://geoserver.org/download/); [Release schedule](https://github.com/geoserver/geoserver/wiki/Release-Schedule); [3.0.0 announcement](https://geoserver.org/announcements/vulnerability/2026/06/11/geoserver-3-0-0-released.html) | None (`SOURCES.md` pinned 3.0.2 / 2.28.6). Check the download page on 2026-12-14 |
| Java for GeoServer | **OpenJDK 21 LTS** (17 allowed). Java 25 is "testing" for 3.0.x only `[GSD/GeoServer/GeoServer - Running in production.md §"Use supported JRE"]` | Per the JDK vendor's LTS policy | Local table | None. Do not run production on Java 25 until GeoServer lists it as supported |
| Servlet container | **Tomcat 11** or **Jetty 12.1** (the tested containers) `[GSD/GeoServer/GeoServer - Running in production.md §"Running on Java 21"]`, or the official container image | Container vendor's policy | Local file | None |
| MapLibre GL JS | **6.x**, latest minor (**6.21.0**, 4 Dec 2026). v6 is **ESM only** and **requires WebGL2** `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - v5-to-v6-migration-guide.md §"v5 to v6 migration guide"]` | No LTS; the latest minor only (industry practice) | [GL JS releases](https://github.com/maplibre/maplibre-gl-js/releases) | **Yes:** `SOURCES.md` recorded 6.20.0 at download; **6.21.0** was released on 4 Dec 2026. No change to the rules here; pin 6.21.x or later from the lockfile |
| MapLibre Native Android | **13.x**, latest (13.7.1 is the newest confirmed, from the October 2026 MapLibre newsletter) | No LTS; latest only | [MapLibre newsletter, October 2026](https://maplibre.org/news/2026-11-03-maplibre-newsletter-october-2026/); [maplibre-native releases](https://github.com/maplibre/maplibre-native/releases) | Not pinned before. **Confirm the exact version** on the releases page at project start |
| MapLibre Native iOS | **7.x** (ios-v7.1.0, as `SOURCES.md` records), through the Swift Package Manager distribution `[GSD/MapLibre/Native-Mobile/MapLibre Native iOS - guides (getting started, Info.plist keys, location privacy, offline, GeoJSON, tiles).md §"Add MapLibre Native as a dependency"]` | No LTS; latest only | [ios-v7.1.0 release entry](https://newreleases.io/project/github/maplibre/maplibre-native/release/ios-v7.1.0) (secondary); [distribution 2026.11.2-globe](https://github.com/maplibre/maplibre-gl-native-distribution/releases/tag/2026.11.2-globe) | None. The October newsletter still listed iOS 6.31.0, so 7.x is recent: read the iOS changelog before the first build |
| MapLibre Style Specification | **Version 8** (style documents carry `"version": 8`) | Follows the renderers | Local PDF (189 pp, printed from the live site after the 2026-12-09 re-download) | The PDF grew from 188 to 189 pages; this file cites only pages checked on 2026-12-09 |

**Upgrade rule.** A **patch or minor** upgrade inside the support window is a normal change (CR in D-08) with the full CI run. A **major** upgrade (PostgreSQL 20, PostGIS 4, GeoServer 4, MapLibre GL JS 7, MapLibre Native 14 or 8) is a planned change: a branch, the full test suite, the TEAM Engine run for every published service (GEO-S §5.1), a visual comparison of the main map styles, a new SBOM and a D-18 note. Re-check every row at project start and every year (`GEO-SEC-11`; Std 6.3.1.33, via master §4.4).

### 3.3 Recording the decision

Record the outcome before the category's Gate 0 closes (P1–P7 §3):

1. **D-18 ADR "Spatial stack"** (context, options, decision, consequences). Context: the GEO-S §3.1 profile choices (domains, service types, publication classes, CRS profile), team skills, hosting. Options: §3.1, including the SQL Server/.NET route. Decision: database and version; whether GeoServer is used or the backend serves OGC API itself; the map client per front end; the tile source. Consequences: support windows and upgrade calendar (§3.2), who maintains each tier. Cite Course p.69 and the open-standards rule (Std 6.3.1.10(b), p.16). The Head of ICT decides; Internal Audit/QA reviews.
2. **D-18 "Stored-procedure rule"** (always): applications and GeoServer read only **views** in a publication schema under read-only roles; writes go through **SQL functions** (`SECURITY INVOKER` by default) or the backend's parameterised data layer under a write role scoped to the tables; every function, trigger and grant is **DBA-approved** (CODEOWNERS, §4.1). This is the same narrow D-18 shape as 7D §3.3 item 2 and `S3-SEC-06`.
3. **D-17 "Client-side map"** for every map client, listing what runs in the client (rendering, client-side filtering of tiles already authorised by the server) and confirming that **no authorisation decision and no validation is made only in the client** (master §7 item 2).
4. **D-18 "Tile, style and font sources"**: self-hosted, or the named provider with its data flow, keys and residency (`GEO-SDI-06`, `GEO-SEC-10`).
5. **D-18 notes** for: any transactional WFS (`GEO-SVC-07`, `GEO-SEC-08`); any GeoServer extension or community module (community modules are unsupported and **must not** go to production without a D-18); any version older than the latest (Std 6.3.1.11, p.16, via master §4.2).

### 3.4 Gaps in the local sources

| Gap | Effect | How this file covers it |
|---|---|---|
| **No lint configuration files** in `Geospatial-Standards/Development/` (the folder holds manuals and guides only) | The "actual config snippets" in §5 cannot all come from a downloaded config file | §5 quotes the **configuration examples in the downloaded documents** (PostGIS constraints and roles, GeoServer rule files, JVM properties and `web.xml`, MapLibre CSP directives). Lint tool configs reuse the kit's existing ones (SQLFluff from 7D §5.1.7; ESLint from 2D §4.4; ktlint/detekt and SwiftLint from 1D) with spatial additions marked industry practice |
| **PostgreSQL/PostGIS version support matrix** (trac.osgeo.org, "Access Denied"; `SOURCES.md`) | Exact end-of-support dates per PostGIS minor not confirmed | The 3.7 release notes give the supported PostgreSQL range (14–19); §3.2 pins the newest minor; re-check at https://trac.osgeo.org/postgis/wiki/UsersWikiPostgreSQLPostGIS |
| **GeoServer CSP and OGC API service pages** are summarised, not complete, in the joined files | Some configuration screens are described only by link | §5.2 cites only the sections present locally; the rest is marked industry practice |
| **No MapLibre binding for Avalonia or Flutter** in the kit | Category 5 Avalonia and category 1 Flutter teams have no local source for a map | Use MapLibre GL JS in a webview (Avalonia) or the community Flutter plugin with a D-18 and the §5.3 rules applied to the native SDK it wraps |
| **Root ICTA PDFs and `Kenya-Standards/` are not in the workspace** since the 2026-12-09 folder deletion (`HANDOVER.md` §2.2) | The Standard, GIF, GEA, InfoSec and Kenyan pages could not be re-opened in this session | Those citations are carried unchanged from the master playbook and GEO-S, where they were checked against the sources; restore the folders before an audit file quotes them |

---

## 4. Rules common to all frameworks

These rules apply whichever of the three stacks is used. §5 adds each stack's own way of meeting them. Where the category development playbook already sets a rule (branching, commits, secrets tooling), it applies unchanged; this section adds the spatial parts.

### 4.1 Repository layout and branching

The category playbook sets the repository, branching and versioning rules (trunk-based development, Conventional Commits carrying the change ID, SemVer, protected main branch): P1 §8, P2 §9, P3 §10, P4 §7, P5 §13, P6 §16, P7 §19. They are not repeated. Spatial code lives in the repositories of the tier it belongs to, in the **same layout in every project**, so reviewers, CI templates and the D-12 header check find things in the same place:

```text
db/                                   PostGIS (in the backend or warehouse repository)
├── migrations/                       versioned, reviewed SQL (Flyway/Liquibase/framework migrations; P3 §6.2)
├── publication/                      views read by GeoServer and the API (one schema: pub_<domain>)
├── functions/                        SQL functions and triggers (DBA-owned)
├── grants/                           roles and grants (DBA-owned)
├── tests/                            pgTAP tests (D-15)
└── reference/                        reference-layer load scripts with source, version and date (GEO-SDI-02)

geoserver/                            GeoServer (its own repository, or a folder of the backend repository)
├── data_dir/                         workspaces/, styles/, security/*.properties, gwc-layers/  (no passwords)
├── docker/                           Dockerfile, JVM options, web.xml overrides
├── teamengine/                       test-suite configuration and saved reports (GEO-S §5.1)
└── docs/adr/  CHANGELOG.md  CODEOWNERS

<frontend or app>/src/map/            MapLibre (inside the web, desktop or mobile repository)
├── styles/                           style JSON per theme (light, high-contrast), sprites, glyph ranges
├── map-view.*                        the one component that creates the map
├── feature-list.*                    the accessible text alternative (GEO-A11Y-01)
└── __tests__/                        unit, component and visual tests
```

**CODEOWNERS is a security control.** It names who must approve each sensitive path:

| Path | Approver | Why |
|---|---|---|
| `db/functions/`, `db/grants/`, any migration that runs `GRANT`, `CREATE FUNCTION`, `CREATE TRIGGER` or touches `spatial_ref_sys` | **DBA** and security lead | Annex 9: DBAs authorise and create functions and triggers (Std p.141, via master §5); `S3-SEC-06`, `S3-SEC-23` |
| `db/reference/`; any change to a CRS, transformation or SRID | **GIS specialist** and data custodian | `GEO-SDI-02`, `GEO-CRS-02`, `GEO-CRS-05` |
| `geoserver/data_dir/security/` (`layers.properties`, `services.properties`, `rest.properties`, user/group and role services) | **Security lead** | `GEO-SEC-02`, `GEO-SEC-07`, `GEO-SEC-09` |
| Any layer or SQL view that exposes personal location | **DPO delegate** and custodian | `GEO-PRIV-01`, `GEO-PRIV-04`, `GEO-PRIV-05` |
| `src/map/` changes that add a source, a tile host or a geolocation call | Application Architect and security lead | D-17; `GEO-SEC-10`, `GEO-PRIV-06` |

**Branch protection** requires every check in §6 to pass, at least one Team Lead review, the DBA for complex SQL and the GIS specialist for CRS changes (Std p.142, via master §5; D-16).

**Never commit data.** Pre-commit hooks (industry practice) block spatial data files outside an allow-listed folder of **synthetic or public** fixtures: `*.shp` and its sidecars, `*.gpkg`, `*.geojson` larger than a fixture limit (for example 1 MB), `*.tif`, `*.mbtiles`, `*.pmtiles`, `*.dump`, `*.backup`. Real boundaries that are public (county boundaries from the authoritative source) may be fixtures; personal locations never are (`GEO-PRIV-08`).

### 4.2 The D-12 module header in each language

Every module carries the header from master §6 (fields 1–11 required; 12–19 recommended). Annex 9 asks for the module name, purpose, brief description, original author and date, a change control list with date, author, ticket, reason and description, and a sample execute statement (Std p.142; checklist p.147, via master §5). The examples below are the **real header for one module in each stack**. A CI check fails the build if a migration, function, view, GeoServer layer definition, style or map module has no header (§6).

**PostGIS (SQL view in the publication schema; SQL comment block):**

```sql
/* =============================================================================
 Module name   : pub_health.v_facility_point
 Purpose       : Public point layer of health facilities for GeoServer and OGC API - Features.
 Description   : Reads core.facility (storage CRS EPSG:21037, Arc 1960 / UTM 37S, per D-04 CRS table)
                 and returns geom transformed once to EPSG:4326 for exchange (GEO-CRS-03),
                 rounded to 6 decimal places (GEO-FMT-03). Only facilities with publication_class
                 = 'PUBLIC' (GEO-SDI-01); sensitive facility types excluded (GEO-PRIV-09).
                 No personal data. Transformation EPSG:<code> (Arc 1960 to WGS 84), as named in the D-04 register (GEO-CRS-05).
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 GIS-004        Requirements : REQ-412, REQ-413
 Custodian     : Ministry of Health, Division of Health Informatics   Steward : <name>
 Security notes: read by role gs_reader only; SELECT granted in db/grants/pub_health.sql
 Unit tests    : db/tests/pub_health/v_facility_point.sql (pgTAP UT-412..UT-417)
 Hard-coding approval : none (classes from ref.publication_class; transformation from ref.crs_transformation)
 Sample execute: SELECT id, name, ST_AsText(geom) FROM pub_health.v_facility_point LIMIT 5;
 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason              | Description
 yyyy-mm-dd | <name> | CR-0231   | Hide mental-health  | Added facility_type exclusion list (BR-077)
============================================================================= */
```

The `<code>` placeholder is deliberate: the project names the transformation the Survey of Kenya confirms (`GEO-CRS-02`, `GEO-CRS-05`).

**GeoServer (layer definition).** GeoServer stores each layer as XML in the data directory. The header goes in a `README.md` beside each workspace folder and, in short form, in the layer's **abstract** field kept in Git; XML comments added by hand are lost when the configuration is saved through the admin console or REST API, which is one more reason to change configuration only through the pipeline (§5.2.2):

```text
geoserver/data_dir/workspaces/health/README.md
Module name   : workspace health (GeoServer)
Purpose       : Publish Ministry of Health spatial layers as WMS, WFS 2.0 (Basic) and OGC API - Features.
Description   : Store pg_health -> PostGIS schema pub_health (role gs_reader, read-only, GEO-SEC-07);
                layer facility_point (Public); layer facility_catchment (Restricted, ROLE_MOH_STAFF).
                Limits per GEO-SEC-05 in wms.xml and wfs.xml; security rules in security/layers.properties.
Original author : <name or account>        Original implementation date : yyyy-mm-dd
Design ref    : D-05 GIS-010   Requirements : REQ-420..REQ-426   Tests : teamengine/ogcapi-features (RT-420), tests/security (RT-430..RT-436)
Hard-coding approval : none (hosts and credentials from environment, §5.2.5)
Sample execute: curl -s "https://maps.<mcda>.go.ke/geoserver/ogc/features/v1/collections/health:facility_point/items?limit=5"
CHANGE CONTROL LIST
yyyy-mm-dd | <name> | CR-0240 | Restrict catchments | facility_catchment moved to Restricted (GEO-SEC-02)
```

**MapLibre style (JSON).** JSON has no comments, so the header goes in the style's root **`metadata`** object, which the Style Specification provides for descriptive information that does not affect the map `[GSD/MapLibre/Style-Specification/MapLibre Style Specification (root, sources, layers, expressions).pdf, p.1]`:

```json
{
  "version": 8,
  "name": "health-facilities-light",
  "metadata": {
    "d12:module": "styles/health-facilities-light.json",
    "d12:purpose": "Public facility map style: basemap, county boundaries, facility points by type.",
    "d12:description": "Sources: self-hosted vector tiles (tiles.<mcda>.go.ke) and pub facility layer. Category colours pass 3:1 against neighbours and each type also differs by icon shape (GEO-A11Y-05). Labels from name_en / name_sw (GEO-A11Y-08).",
    "d12:author": "<name or account>",
    "d12:created": "yyyy-mm-dd",
    "d12:design-ref": "D-05 UI-031",
    "d12:requirements": "REQ-440, REQ-441",
    "d12:tests": "src/map/__tests__/style.test.ts (UT-440..UT-446)",
    "d12:hard-coding": "none",
    "d12:sample-execute": "new Map({container: 'map', style: '/styles/health-facilities-light.json'})",
    "d12:changes": [
      "yyyy-mm-dd | <name> | CR-0250 | High-contrast pair | Added icon shapes for colour-blind users"
    ]
  },
  "sources": {},
  "layers": []
}
```

**MapLibre code (TypeScript, Kotlin, Swift)** uses the comment form of the category development playbook (2D §4.2, 1D §4.2), with the map-specific fields filled in: the sources and their publication class, the D-17 reference, and the accessibility alternative.

```ts
/**
 * Module name : FacilityMap
 * Purpose     : Show health facilities on a map with an equivalent, keyboard-usable list.
 * Description : Creates one maplibre-gl Map from the self-hosted style; syncs selection between map and
 *               FacilityList (GEO-A11Y-01, -02); no geolocation unless the user presses "Near me" (GEO-PRIV-06).
 *               Client-side code approved in D-17 CSA-006; all filtering of Restricted data is server-side.
 * Original author : <name or account>          Original implementation date : yyyy-mm-dd
 * Design ref : D-05 UI-031      Requirements : REQ-440, REQ-442     Unit tests : UT-450..UT-458
 * Hard-coding approval : none   Sample execute : render(<FacilityMap county="047" />)
 * CHANGE CONTROL LIST
 * Date       | Author | Change ID | Reason        | Description
 * yyyy-mm-dd | <name> | CR-0252   | Keyboard pan  | Added arrow-key pan buttons (GEO-A11Y-03)
 */
```

Module size follows Annex 9's "about 4 pages" rule (Std p.147, via master §5): a SQL view with more than a few CTEs is split into a base view and a publication view; a style over a few hundred lines is split by theme (basemap, thematic, labels) and assembled at build; a map component that also handles data loading is split.

### 4.3 Naming

| Item | Rule | Source |
|---|---|---|
| Schemas, tables, columns | `snake_case`, lower case, English, no quoted identifiers; the kit's PostgreSQL naming (P3 §6.1; 7D §4.3) | P3 §6.1; [ERP 6.1.2.6(f), p.17] (English in code) |
| Geometry columns | `geom` for the storage geometry; `geom_<srid>` for a stored copy in another CRS (for example `geom_4326`); `geog` for a `geography` column | Industry practice; one name lets reviewers and CI find every spatial column |
| Spatial indexes | `<table>_<column>_gist` (or `_brin`, `_spgist`) | Industry practice |
| Publication schemas and views | Schema `pub_<domain>`; view `v_<entity>_<geometry type>` (for example `v_facility_point`) | Industry practice; GeoServer stores point only at these (§5.2.2) |
| GeoServer workspaces, stores, layers | Workspace = domain (`health`); store `pg_<domain>`; layer = view name without `v_`; namespace URI under the MCDA's domain (`https://<mcda>.go.ke/ns/health`). GeoServer recommends serving data "with your own namespace (and provide a correct URI)" and removing default layers `[GSD/GeoServer/GeoServer - Running in production.md §"Personalize your server"]` | Local file; `GEO-SVC-10` (persistent URIs) |
| Layer and attribute names for WFS | XML-safe names only (letters, digits, `_`; not starting with a digit), because GML output follows the XML character rules `[GSD/GeoServer/GeoServer - OGC API Features and WFS (incl. axis order).md §"Layer and attribute naming considerations"]` | Local file |
| Style layers (MapLibre) | `<source>-<theme>-<geometry>` (`health-facility-symbol`); one ID per layer, never reused | Industry practice |
| CRS references | Always the authority and code (`EPSG:21037`), never a bare integer in configuration or documentation; in SQL the SRID integer appears only with a comment naming the CRS | `GEO-CRS-01` |
| User-facing names | The name in D-20 with its Kiswahili translation from the glossary (§4.8) | `GEO-A11Y-08` |

### 4.4 Error handling and logging (no personal data in logs)

| Rule | PostGIS | GeoServer | MapLibre |
|---|---|---|---|
| **Never log coordinates of people.** A point, trail or address of a person is personal data [DPA s.2, p.7]; [GN-ET p.7]; logs are protected and minimised (InfoSec 11.14.10; `S3-OPS-04`) | `log_statement` is not `all` in production (it would log literal coordinates); `log_min_duration_statement` logs only the query shape with parameters, so parameterise every query | **PRODUCTION** logging profile, where only problems are written `[GSD/GeoServer/GeoServer - Running in production.md §"Use production logging"]`; request logging, if enabled for troubleshooting, excludes bodies and is time-limited | No `console.log` of features, user position or map click coordinates; analytics events carry the action and zoom, never the coordinates (`S1-SEC-04`) |
| **Generic errors to the client** (`GEO-SEC-04`; InfoSec 10.4.6; `S3-SEC-21`) | Functions raise coded errors (`SQLSTATE` plus a code from one error table); messages carry no SQL or values | No stack traces or versions in OGC exceptions; service strategy chosen so errors are reported properly (§5.2.5) | Map errors (tile, style, WebGL) shown as a plain message with a retry and the list view still working |
| **Fail closed on invalid data** (`GEO-FMT-01`) | Check constraints reject invalid geometry and wrong SRID (§5.1.3) | A layer whose store fails is disabled, not served empty without notice | An invalid style fails the build (§5.3.6, style validation), not the user |
| **Retry, log, alert** on integration failures (Std Annex 8, p.132, via master §4.6) | Loader jobs retry with back-off and quarantine failed batches | Connection pool validates connections and times out (§5.2.3) | Tile and style requests retry with back-off through the renderer; persistent failure reported to monitoring without coordinates |
| **One error set** (Std p.146, via master §5) | Error codes in one reference table | Exception texts are the standard OGC codes; custom messages in one file | User-facing map messages in the translation files (§4.8) |
| **Correlation** | `application_name` and the request ID set per connection (`SET application_name`) so slow queries trace to a request | GeoServer request ID in the proxy logs | Request ID header on API calls (2D §4.6) |

Logs go to the SIEM and are retained per the category's logging policy. Time is UTC (InfoSec 11.14.13).

### 4.5 Secrets

Database passwords, GeoServer keystore passwords, admin credentials and tile-provider keys are held in the secrets manager, never in code, data-directory files in Git, style JSON or URLs (`S3-SEC-27`; InfoSec 10.4.3; `GEO-SEC-10`).

| Stack | How | Never |
|---|---|---|
| PostGIS | Credentials injected by the platform at run time; one login per service (P3 §6.4); TLS client certificates where the platform supports them | Passwords in migrations, in `pg_hba.conf` comments, or in GeoServer store files in Git |
| GeoServer | Store connection parameters (host, user, password) set from environment variables through GeoServer's catalogue parameterisation, which the manual links to from its password section; that section also notes that parametrising a **user** password works only with plain or reversible storage `[GSD/GeoServer/GeoServer - Security.md §"Parametrized Passwords"]`, so the kit does not parametrise user passwords; any local user password **digested** (non-reversible; local users only for break-glass, §5.2.5) and store passwords under **Strong PBE** (`crypt2`), never `plain:` or Weak PBE `[GSD/GeoServer/GeoServer - Security.md §"Password-based encryption"]`; the keystore password file `security/masterpw.info` removed after setup, because GeoServer itself calls it "a security risk" `[GSD/GeoServer/GeoServer - Security.md §"Keystore password"]` | `plain:` passwords; Weak PBE (`crypt1`, MD5-based); the data directory's `security/` folder in a public image |
| MapLibre | **No secret in the client.** A tile or geocoder key that must reach the browser or app is a **public, restricted key** (limited to the MCDA's origins or app IDs, with quotas), recorded in D-14; anything secret goes through a server-side proxy (`S2-SEC-24`, `GEO-SEC-10`). On iOS, `MLNApiKey` in `Info.plist` is readable by anyone with the app `[GSD/MapLibre/Native-Mobile/MapLibre Native iOS - guides (getting started, Info.plist keys, location privacy, offline, GeoJSON, tiles).md §"MLNApiKey"]`, so it may hold only such a restricted key | Keys in URLs of a style committed to Git (`GEO-SEC-10`; InfoSec 10.4.4); keys in query strings logged by proxies |

### 4.6 Dependencies and SBOM

- **Pin and lock everything** (`S2-SEC-26`, `S3-SEC` supply-chain rows of the category `nS` file): the PostgreSQL major and PostGIS minor in the database image tag and in `CREATE EXTENSION postgis VERSION '3.7.x'` checks (§5.1.11); the GeoServer image by digest, with the list of extensions and their versions; `maplibre-gl` exactly in `package.json` and the lockfile; MapLibre Native by exact version in Gradle and Swift Package Manager.
- **The geospatial libraries are dependencies too.** PostGIS pulls in GEOS, PROJ and (for rasters) GDAL; GeoServer bundles GeoTools and GeoWebCache (3.0.2 ships GeoTools 35.2 and GeoWebCache 2.0.2, per the GeoServer blog); MapLibre Native bundles its own renderer. The SBOM lists each with its version (`GEO-SEC-11`).
- **The PROJ database and EPSG dataset version** are recorded in the release record (`GEO-CRS-01`: "the EPSG dataset version used is recorded in D-04"), because a PROJ upgrade can change a transformation's result (`GEO-CRS-05`). Read it with `SELECT postgis_full_version();` (industry practice).
- **Audit on every build** with the category's tools (npm audit or equivalent, Gradle and SwiftPM audit, container image scan for the database and GeoServer images). A critical or high vulnerability fails the build unless a time-limited exception is recorded in D-18 (`S3-SEC-04` remediation times).
- **SBOM per release** in CycloneDX (the category CI/CD section), including the database and GeoServer images, the GeoServer extensions, the client libraries and the **style, sprite and font assets** with their sources and licences.
- **Fewer is safer**: no GeoServer **community modules** in production (unsupported; D-18 if unavoidable); no MapLibre plugins from unknown authors; no Mapbox packages (proprietary licence, §3.1).

### 4.7 Data access and the stored-procedure rule

This is how the narrow D-18 of §3.3 item 2 is implemented (`S3-SEC-06`; `GEO-SEC-07`):

| Role (PostgreSQL) | Can | Cannot | Used by |
|---|---|---|---|
| `owner_<schema>` | Own the tables and views; `NOLOGIN` | Log in | Nobody logs in as owner |
| `migrator` | Run reviewed migrations in CI/CD | Read data interactively | The pipeline only |
| `gs_reader` | `SELECT` on `pub_<domain>` views; read `geometry_columns`, `geography_columns`, `spatial_ref_sys` | Base tables; any write; `spatial_ref_sys` writes | GeoServer stores (read-only) |
| `api_reader` / `api_writer_<domain>` | Read publication views; call write functions or write specific tables through the backend's parameterised data layer | DDL; tables of other domains | The backend service (3D) |
| `loader_<source>` | Insert into its staging tables | Read other sources | Each ingestion job |
| `dba_admin` | Grants, functions, triggers, `spatial_ref_sys` changes | Be used by any service | Named DBAs through privileged access |

The PostGIS workshop shows the reason for the reader role: a user granted only the data table "cannot run an ST_Transform call" until it can read `spatial_ref_sys`, and its fix is a `postgis_reader` role with `SELECT` on `geometry_columns`, `geography_columns` and `spatial_ref_sys` `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - security.pdf, p.2]`. The same page gives a `postgis_writer` role `INSERT, UPDATE, DELETE` on `spatial_ref_sys`; **the kit gives that power only to `dba_admin`**, because changing a CRS definition silently changes every transformation that uses it (`GEO-CRS-05`).

**No SQL is built from user input** (Std p.146, via master §5; `GEO-SEC-03`): bbox, CRS, filter and limit values are bound parameters; GeoServer SQL views follow §5.2.5.

### 4.8 Internationalisation (English and Kiswahili)

Map labels, legends, layer names and instructions are in **English and Kiswahili** (`GEO-A11Y-08`). Code, identifiers, column names, comments and log messages stay in English [ERP 6.1.2.6(f), p.17].

- **Place names** come from the authoritative gazetteer (`GEO-SDI-02`), stored as `name_en` and `name_sw` (and other local names where the custodian provides them); a missing translation falls back to the official name, never to a machine translation.
- **MapLibre styles** choose the label with an expression on the language (`["coalesce", ["get", "name_sw"], ["get", "name_en"]]`), so one style serves both languages; expressions are the Style Specification's mechanism for data-driven values `[GSD/MapLibre/Style-Specification/MapLibre Style Specification (root, sources, layers, expressions).pdf, p.119]`.
- **GeoServer** service metadata (title, abstract, keywords) is filled in English and Kiswahili where the client shows it; layer titles carry both.
- **Numbers, distances and areas** are formatted for the locale at display only; stored values are SI units (metres, square metres) and decimal degrees.

### 4.9 Accessibility (WCAG 2.2 AA and KS 2952)

Every map interface meets **WCAG 2.2 AA**, which includes the WCAG 2.1 AA that KS 2952 requires [KS2952 10.1, p.42]; native apps fall under KS 2952 clause 12 [KS2952 12.1.1(e), p.60]. GEO-S §4.8 sets what that means for maps; in code it means:
- **A text alternative with the same information** for every map: a short description and a list or table of the features shown, synchronised with the map (`GEO-A11Y-01`; §5.3.9).
- **Keyboard and single-pointer operation** of every map function, with visible focus not hidden by panels (`GEO-A11Y-02`, `GEO-A11Y-03`).
- **Colour never the only cue**, 3:1 contrast for meaningful symbols and boundaries, 4.5:1 for map text (`GEO-A11Y-05`), checked on the style in CI (§6).
- **Map exports** (PDF maps, GeoServer print output) carry alternative text and a data table (`GEO-A11Y-09`).

### 4.10 Hard-coding approvals (D-14)

Annex 9: hard-coding is avoided; if unavoidable, it is identified and approved in writing by the BA (Std p.142, via master §5; D-14). In spatial code:

| Value | Where it lives | Not |
|---|---|---|
| SRIDs and transformations (`GEO-CRS-01`, `GEO-CRS-05`) | `ref.crs_profile` and `ref.crs_transformation` tables, loaded from the D-04 CRS table; the typmod in a column definition is the one accepted literal (it is the schema itself) | SRID integers scattered through queries |
| Publication classes, sensitive-place lists (`GEO-PRIV-09`) | Reference tables owned by the custodian | `WHERE facility_type NOT IN (...)` typed into a view (allowed only for a short, stable list recorded in D-14) |
| Service limits (`GEO-SEC-05`) | GeoServer service configuration from environment or the data directory in Git; API settings | Constants in code |
| Generalisation levels, grid sizes, precision (`GEO-PRIV-04`, `GEO-FMT-03`) | A versioned, DPO-approved parameter table or config, recorded in the release record | Numbers inside SQL views |
| Map defaults (centre, zoom, bounds of Kenya) | Configuration file per deployment | Literals in components |
| Tile, style and font URLs; restricted public keys | Environment configuration; the style references a relative or configured base URL | Full URLs with keys in committed styles |

Each unavoidable literal gets a D-14 entry (value, reason, approver, review date) and the D-14 reference in the module header (§4.2).

---

## 5. Framework rules

Each framework has the same eleven subsections. Where a rule enforces a GEO-S requirement, the ID is given.

### 5.1 PostGIS

#### 5.1.1 Language and style

- **SQL style is the kit's PostgreSQL style:** lower-case keywords and identifiers, explicit `inner join`/`left join`, no `select *` in views, `timestamptz` for times (7D §5.1.1; P3 §6.1). Linted by SQLFluff with the 7D configuration (§5.1.7).
- **Use the typed geometry column**, never bare `geometry`: `geom geometry(MultiPolygon, 21037)`. PostGIS supports two type modifiers, the spatial type (with Z, M or ZM suffixes) and the SRID; "If omitted, the SRID defaults to 0" `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Data Management (geometry, geography, SRIDs, validity, indexes).pdf, p.42]`; `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Data Management (geometry, geography, SRIDs, validity, indexes).pdf, p.43]`. SRID 0 is "unknown CRS", which `GEO-CRS-01` forbids in production.
- **One storage SRID per database** for each kind of data. The workshop calls it "best practice to choose one SRID for all the tables in your database" and to transform only when reading or writing for external applications, because spatial indexes are built in the stored SRID and are often not used if comparisons are done in another `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - projection.pdf, p.2]`. The kit's storage CRS is the one in the D-04 CRS profile (`GEO-CRS-02`); exchange copies in EPSG:4326 are produced in publication views (`GEO-CRS-03`).
- **`geometry` or `geography`.** For data inside Kenya, use `geometry` in the projected storage CRS: the manual advises that "If your data is contained in a small area, you might find that choosing an appropriate projection and using GEOMETRY is the best solution, in terms of performance and functionality available" `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Data Management (geometry, geography, SRIDs, validity, indexes).pdf, p.20]`. Use `geography` (results in metres on the spheroid) for data that crosses UTM zones 36 and 37 and needs true distances, or for regional and continental data (`GEO-CRS-08`).
- **Never measure in degrees or Web Mercator.** `ST_Distance`, `ST_Area` and `ST_Length` on EPSG:4326 `geometry` return degrees; on EPSG:3857 they are distorted. Measure on the projected storage CRS or on `geography` (`GEO-CRS-08`).
- **Index-aware predicates only in `WHERE` and `ON`:** `ST_Intersects`, `ST_Contains`, `ST_Within`, `ST_DWithin` and the other named predicates "automatically add a bounding box operator"; "Functions such as ST_Distance do not use indexes" `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Spatial Queries.pdf, p.12]`. So "within 5 km" is `ST_DWithin(a.geom, b.geom, 5000)`, never `ST_Distance(...) < 5000`.
- **Do not confuse `&&` with an exact test.** `&&` means "bounding boxes overlap"; the workshop shows the same population query returning 49,821 with `&&` and 26,718 with `ST_Intersects` `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - indexing.pdf, p.4]`. Use `&&` alone only for a deliberate coarse filter.
- **No mixed-SRID operations.** PostGIS raises "Operation on mixed SRID geometries" `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - projection.pdf, p.2]`; transform explicitly with the transformation the D-04 register names, never `ST_SetSRID` to "fix" a mismatch (`ST_SetSRID` only labels, it does not transform) `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - projection.pdf, p.3]`.
- **Removed functions:** `ST_MemCollect` is removed in 3.7 (§3.2); use `ST_Collect`. A CI query of `pg_proc` dependencies catches views that use removed functions before an upgrade (§5.1.11).

#### 5.1.2 Project structure and architecture

- **Spatially enable with the extension mechanism only.** `CREATE EXTENSION postgis;` and, only when needed, `postgis_raster` and `postgis_topology` `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.5]`. The script-based install is "discouraged" (same page) and is not used. The extension is created by `dba_admin` in the first migration, in its own schema where the platform allows (for example `extensions`), and listed in the database image definition.
- **Schemas by purpose.** The workshop gives the reasons: bulk actions, separate backup schedules, separate restore, version cut-over by schema name, and isolation of analysis tables from production `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - schemas.pdf, p.2]`. The kit uses: `core` (authoritative tables), `ref` (reference layers, CRS profile, code lists), `staging_<source>` (loads), `pub_<domain>` (views read by GeoServer and the API), `audit`. **No application data in `public`**, which is left for the PostGIS objects; the workshop's backup chapter makes the same point: keeping data out of `public` "allows far easier upgrades" `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - backup.pdf, p.1]`.
- **Four-tier separation** (Course pp.8–9, via master §4.8): the database holds data and spatial logic that must be consistent everywhere (validity, CRS, generalisation for release); the backend (3D) holds business rules and authorisation; GeoServer only publishes; the client only renders.
- **Every spatial table** has a primary key (GeoServer treats a table without one as read-only, and WFS-T needs one `[GSD/GeoServer/GeoServer - PostGIS data stores, SQL views and connection pooling.md §"Primary keys"]`), the audit columns of P3 §6.1, a typed geometry column, a spatial index and the check constraints of §5.1.3.
- **Views published to GeoServer** must be registered in `geometry_columns`: with a typmod column in the view this happens automatically; otherwise GeoServer needs the manual entry its manual shows `[GSD/GeoServer/GeoServer - PostGIS data stores, SQL views and connection pooling.md §"Publishing a PostGIS view"]`. The kit casts the view's geometry to a typmod (`geom::geometry(Point, 4326)`) so no manual entry is needed.

#### 5.1.3 State and data

**Validity and SRID are enforced in the database**, not left to loaders. PostGIS "does not check for validity when loading geometry"; the manual's remedy for untrusted sources is a check constraint `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Data Management (geometry, geography, SRIDs, validity, indexes).pdf, p.37]`:

```sql
/* Module name : core.facility (DDL extract) ... full D-12 header as §4.2 */
create table core.facility (
    facility_id        bigint generated always as identity primary key,
    name_en            text not null,
    name_sw            text,
    facility_type      text not null references ref.facility_type (code),
    publication_class  text not null references ref.publication_class (code),   -- GEO-SDI-01
    geom               geometry(Point, 21037) not null,   -- Arc 1960 / UTM 37S: storage CRS per D-04 (GEO-CRS-01, -02)
    source_id          text not null references ref.source_register (source_id), -- lineage (GEO-SDI-07)
    created_at         timestamptz not null default now(),
    created_by         text not null,
    updated_at         timestamptz,
    updated_by         text,
    row_version        integer not null default 1,
    constraint facility_geom_valid_check check (ST_IsValid(geom)),             -- GEO-FMT-01; manual p.37
    constraint facility_geom_not_empty   check (not ST_IsEmpty(geom))
);
create index facility_geom_gist on core.facility using gist (geom);            -- §5.1.8
```

For polygon layers add `check (ST_IsValid(geom))` in the same way; points cannot be invalid, and the workshop notes lines and points have no validity rules of their own `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - validity.pdf, p.1]`, but a zero-length line is invalid in PostGIS's check `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Data Management (geometry, geography, SRIDs, validity, indexes).pdf, p.34]`.

**Repairing invalid input** is a documented, tested rule (`GEO-FMT-01`): load into staging, test with `ST_IsValid` and record `ST_IsValidReason` `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - validity.pdf, p.2]`, repair with `ST_MakeValid`, and keep the original for review, as the workshop's bulk-repair pattern does `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - validity.pdf, p.3]`. Because a repaired shape "may not conform to your intuition" (same page), every repaired feature is logged in the rejected-geometry log (D-26) and the custodian reviews the list before the batch is promoted.

**Custom CRS definitions** (for example a KENREF realisation once the Survey of Kenya publishes it) are inserted in the user range only: valid SRIDs are above 0 and below 999000, 999000–999999 is reserved, and the manual suggests the 910000–910999 range for custom entries `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.11]`. Fill **`srtext`** (WKT), not only `proj4text`, because GeoServer, QGIS and other programs read `srtext` `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - projection.pdf, p.1]`; write it as WKT2 with its identifier (`GEO-CRS-06`). Only `dba_admin` may insert, with the GIS specialist's approval (§4.1).

**History and retention.** Personal location tables carry a retention date and are covered by the deletion job (`GEO-PRIV-02`; [DPA s.39, p.26]); history tables of moving objects (field staff, vehicles) are partitioned by time so whole partitions can be dropped at expiry (industry practice).

**Test data** in non-production databases is synthetic or shifted (`GEO-PRIV-08`; InfoSec 11.10).

#### 5.1.4 Calling the backend contract

PostGIS is the data tier; its "contract" is the **publication views and write functions** that the backend and GeoServer use (§4.7), and the API contract of the backend in front of it.
- **Views are the read contract.** Columns, types, geometry type and SRID of a `pub_` view change only through a versioned view (`v_facility_point_v2`) with the old one kept for the deprecation period (`GEO-SVC-11`); a pgTAP test pins each view's columns and geometry type (§5.1.6).
- **Exchange formats from SQL:** `ST_AsGeoJSON(geom, 6)` for GeoJSON with **6 decimal places** (`GEO-FMT-02`, `GEO-FMT-03`), output from an EPSG:4326 geometry with longitude first; `ST_AsMVT` for vector tiles where the backend serves tiles itself. Precision for person-related points is lower or the points are aggregated first (`GEO-PRIV-04`).
- **The API layer (3D)** exposes OGC API – Features paths (`/collections/{id}/items`) with `limit` capped (`GEO-SVC-03`), `bbox` validated, and the OpenAPI 3.1 description first (`GEO-SVC-04`; `S3-API-01`). It binds bbox and limit as parameters:

```sql
-- pub_health.items_in_bbox: called by the API with bound parameters only (GEO-SEC-03)
select facility_id, name_en, name_sw, facility_type,
       ST_AsGeoJSON(geom, 6)::json as geometry          -- GEO-FMT-02, -03
from pub_health.v_facility_point
where geom && ST_MakeEnvelope($1, $2, $3, $4, 4326)     -- bbox in CRS84 order: minlon, minlat, maxlon, maxlat (GEO-CRS-04)
order by facility_id
limit least($5, 1000);                                   -- documented maximum (GEO-SVC-03, GEO-SEC-05)
```

- **Axis order at the boundary.** `ST_MakeEnvelope` and `ST_Point` take x, y (longitude, latitude for EPSG:4326). A contract test sends a known Kenyan point (a county headquarters) through every interface and checks it comes back in the stated order (`GEO-CRS-04`).

#### 5.1.5 Security

| Rule | How | Enforces |
|---|---|---|
| Least-privilege roles; no service owns a table; no `BYPASSRLS` | Roles of §4.7, created in `db/grants/` | `S3-SEC-23`, `S3-SEC-06`, `GEO-SEC-07` |
| Read access to the PostGIS metadata tables only through a reader role | `grant select on geometry_columns, geography_columns, spatial_ref_sys to gs_reader` (workshop pattern) `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - security.pdf, p.2]` | Least privilege; `GEO-CRS-05` (no one but the DBA changes CRS definitions) |
| **TLS for every connection; no `trust`** | `pg_hba.conf` with `hostssl ... scram-sha-256` lines only, limited to the service subnets. The workshop explains that `pg_hba.conf` limits host access by network and method, and that `trust` "skips authentication entirely" `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - security.pdf, p.6]`; the kit allows no `trust` line, local or remote | `S3-SEC-26`; GIF p.40 |
| Row-level security for multi-county or multi-agency data | RLS policies on `core` tables keyed by jurisdiction, with `pub_` views `security_invoker = true` so the caller's policies apply | `S3-SEC-14`; `GEO-SEC-02` |
| Personal locations encrypted and restricted | Volume encryption at rest (P3 §6.4); point-level personal tables in a separate schema readable only by the roles in D-45; every read through a logged function | `GEO-PRIV-07`; [DPA s.41, p.27] |
| No dynamic SQL from input | Parameters only; any `EXECUTE format(...)` in a function uses `%I`/`%L` and is DBA-reviewed | `GEO-SEC-03`; Std p.146 |
| Raster drivers and out-of-database rasters stay **off** unless needed | They are disabled by default; enabling needs `POSTGIS_ENABLE_OUTDB_RASTERS` and `POSTGIS_GDAL_ENABLED_DRIVERS` `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.3]`; never `ENABLE_ALL` `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.4]`: list only the drivers needed (for example `GTiff`), with a D-18 | Attack-surface reduction (industry practice); `GEO-SEC-11` |
| Patched, supported versions | Database image rebuilt on each PostGIS or PostgreSQL patch | `GEO-SEC-11`; Std 6.3.1.33 |

#### 5.1.6 Testing

| Level | Tool | What | Target |
|---|---|---|---|
| Unit (database) | **pgTAP** (P3 §6.3) in a container with the pinned PostgreSQL and PostGIS | Every function and view: columns and geometry type; SRID of each geometry column; validity constraint rejects a bow-tie polygon; `ST_DWithin` results on fixed fixtures; generalisation output for person data has no point finer than the release grid | Every function and publication view has tests (D-15) |
| CRS and transformation | pgTAP with control points | Known Survey of Kenya control points transformed with the registered transformation fall within the stated accuracy; area and distance of a fixture parcel match a reference within tolerance | `GEO-CRS-05`, `GEO-CRS-08` |
| Security | pgTAP and a role-switch script | Each role sees only what D-45 allows (`set role gs_reader; select ... from core.facility` must fail); RLS per jurisdiction; `spatial_ref_sys` writes refused for all but `dba_admin` | `GEO-SEC-02`; Std p.147 ("security tested by changing roles") |
| Integration | Backend tests (3D) against the containerised database | API returns RFC 7946 GeoJSON, `limit` capped, bbox validated, axis order correct | `GEO-FMT-02`, `GEO-SVC-03`, `GEO-CRS-04` |
| Performance | `EXPLAIN (ANALYZE, BUFFERS)` on the main queries with production-sized synthetic data | Spatial index used; budget met (§5.1.8) | §5.1.8 |

Fixtures are synthetic or public reference data (§4.1). Coverage: every publication view and function, and every business rule in D-03 that is implemented in SQL.

#### 5.1.7 Static analysis and lint configuration

**SQLFluff** uses the kit's PostgreSQL configuration from 7D §5.1.7 (dialect `postgres`, lower-case policies, 80-character lines, blocked words), which comes from SQLFluff's documented new-project configuration. For PostGIS migrations outside dbt the templater is `raw`, and the blocked-words rule adds the spatial operations that only the DBA may run (industry practice; the option `convention.blocked_words` is the one 7D cites from the local SQLFluff default configuration):

```ini
# db/.sqlfluff  (extends 7D §5.1.7; spatial additions marked)
[sqlfluff]
dialect = postgres
templater = raw
exclude_rules = ambiguous.column_count, structure.column_order
max_line_length = 100            # WKT and long ST_ calls; recorded in D-18 against 7D's 80
large_file_skip_fail = True

[sqlfluff:rules:capitalisation.keywords]
capitalisation_policy = lower
[sqlfluff:rules:capitalisation.identifiers]
extended_capitalisation_policy = lower
[sqlfluff:rules:capitalisation.functions]
extended_capitalisation_policy = consistent   # PostGIS functions are written ST_Name as in the manual

[sqlfluff:rules:convention.blocked_words]
# Only db/grants/ and db/functions/ (DBA-owned, own .sqlfluff) may contain these: GEO-CRS-05, S3-SEC-06
blocked_words = spatial_ref_sys, ST_SetSRID, UpdateGeometrySRID, ST_MemCollect, bypassrls, superuser, grant
```

`ST_SetSRID` is blocked outside DBA-reviewed loaders because it relabels a CRS without transforming (§5.1.1). `ST_MemCollect` is blocked because 3.7 removed it (§3.2).

**Schema checks in CI** (industry practice; a short SQL script run after migrations, failing the build on any row returned):

```sql
-- 1. No geometry column without a declared SRID (GEO-CRS-01)
select f_table_schema, f_table_name, f_geometry_column
from geometry_columns where srid = 0 and f_table_schema not in ('public');
-- 2. No generic geometry type in core or pub schemas (typmod required, §5.1.1)
select f_table_schema, f_table_name from geometry_columns
where type = 'GEOMETRY' and f_table_schema ~ '^(core|pub_)';
-- 3. Every core geometry column has a GiST, BRIN or SP-GiST index (§5.1.8)
select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
join geometry_columns g on g.f_table_schema = n.nspname and g.f_table_name = c.relname
where n.nspname = 'core' and not exists (
  select 1 from pg_index i join pg_class ic on ic.oid = i.indexrelid
  join pg_am am on am.oid = ic.relam
  where i.indrelid = c.oid and am.amname in ('gist','brin','spgist'));
-- 4. Every polygon or line column in core has a validity check (GEO-FMT-01)
select g.f_table_name, g.f_geometry_column from geometry_columns g
where g.f_table_schema = 'core' and g.type ~ '(POLYGON|LINESTRING)'
  and not exists (
    select 1 from pg_constraint c
    where c.conrelid = format('%I.%I', g.f_table_schema, g.f_table_name)::regclass
      and c.contype = 'c' and pg_get_constraintdef(c.oid) ilike '%st_isvalid%');
```

#### 5.1.8 Performance budgets

| Item | Budget (default; set the real figures in D-03) | How |
|---|---|---|
| Feature query for one map view (bbox, ≤ 1,000 features) | p95 ≤ 200 ms in the database | GiST index; index-aware predicates (§5.1.1) |
| Vector tile from SQL (`ST_AsMVT`) | p95 ≤ 100 ms per tile; ≤ 500 KB per tile | Simplify per zoom; tile cache in front |
| Bulk load | Index and `ANALYZE` after load | The workshop: run `ANALYZE` after bulk loads and `VACUUM` after large batch updates rather than wait for autovacuum `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - indexing.pdf, p.5]` |

- **Index every geometry column** once a table "exceeds a few thousand rows" `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Data Management (geometry, geography, SRIDs, validity, indexes).pdf, p.62]`; the kit indexes all of them (CI check 3). BRIN only for very large, insert-ordered, append-only data (the manual describes BRIN as appropriate only for limited cases) `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Data Management (geometry, geography, SRIDs, validity, indexes).pdf, p.61]`.
- **Small tables of large geometries** (for example 47 detailed county boundaries) may be ignored by the planner; check with `EXPLAIN ANALYZE` and, if needed, keep a cached bounding-box column `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Performance Tips.pdf, p.1]`; `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Performance Tips.pdf, p.2]`. Also keep a **generalised copy** of boundaries per display scale for maps.
- **`CLUSTER`** a mostly read-only table on its spatial index to improve locality `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Performance Tips.pdf, p.3]`; drop unused Z/M dimensions once with `ST_Force2D` to avoid per-query conversion `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Performance Tips.pdf, p.3]`.
- **Memory settings** are a DBA decision recorded in D-42: `shared_buffers` about 25–40% of RAM, `work_mem` and `maintenance_work_mem` raised for spatial workloads, `max_parallel_workers_per_gather` above 0 so `ST_Intersects` joins can run in parallel `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.2]`; `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.3]`.

#### 5.1.9 Accessibility

PostGIS has no user interface. It supports accessibility by providing what the text alternative needs: every publication view carries the **human-readable attributes** (name in English and Kiswahili, address, type label) the feature list shows (`GEO-A11Y-01`, `GEO-A11Y-08`), and a non-spatial **list endpoint** of the same features, sortable by name and administrative area, exists beside every map layer.

#### 5.1.10 Build, signing and release

- **Migrations** run in the pipeline under `migrator`, expand-then-contract (P3 §6.2), with the DBA's approval for production (P3 §17 step 8).
- **The database image** (PostgreSQL + PostGIS + GEOS/PROJ/GDAL) is built from a pinned base, scanned, given a CycloneDX SBOM and **signed**, then promoted unchanged (P3 §17 step 6).
- **Backups:** custom-format dumps (`pg_dump -Fc`), which the manual says can always be restored with a hard upgrade `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.7]`, plus continuous archiving for changing data, since online backup "is the basis for replication and stand-by systems" `[GSD/PostGIS/Workshop-Practices/PostGIS workshop - backup.pdf, p.1]`. Restores are tested quarterly at the second Kenyan site (P3 §6.5).
- **Reference-layer releases** (boundaries, gazetteer) are loaded by a script that records the source, version and date (`GEO-SDI-02`) and are released with the GEO-S §5 checklist items 1–3.

#### 5.1.11 Upgrade policy and support windows

- **Minor or patch (soft upgrade):** `SELECT postgis_extensions_upgrade();` after installing the new packages `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.7]`; run the full pgTAP suite and the CRS control-point tests before and after.
- **When a soft upgrade is not possible** (an error such as "No migration path defined"), back up, create a fresh database with the extension and restore `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.8]`; a **hard upgrade** uses a custom-format dump and `postgis_restore` into the new database, keeping the error log `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.10]`. Custom SRIDs outside the valid range are moved during restore (p.11), so keep custom entries in the 910000 range from the start (§5.1.3).
- **PostgreSQL major upgrade** follows 7D §3.2 and P3 §19; check first that the PostGIS minor supports the new major (3.7: PostgreSQL 14–19).
- **Before every upgrade** list dependencies on removed or deprecated functions (for 3.7, `ST_MemCollect`) and rewrite them first; the manual's advice is to upgrade views and functions before dumping rather than load `legacy.sql` `[GSD/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf, p.10]`.
- **Compare PROJ and EPSG versions** before and after (`postgis_full_version()`): a changed transformation is a change to data and needs the custodian's sign-off (`GEO-CRS-05`).

### 5.2 GeoServer

#### 5.2.1 Language and style

GeoServer is configured more than coded. The "code" is the **data directory** (workspaces, stores, layers, styles, service settings, security rule files), the **container image** and its JVM options, and any SLD or CSS styles. The rules:
- **Configuration is text in Git and is deployed by the pipeline** (through the REST API or by building the data directory into the image). Hand changes in the production admin console are forbidden: they bypass review (D-16), change control (D-08) and the audit log of changes (InfoSec 11.13).
- **Use an external data directory**, separate from the application; GeoServer recommends it because upgrades then carry "no risk of configuration information being overwritten" `[GSD/GeoServer/GeoServer - Running in production.md §"Use an external data directory"]`.
- **Fill the service metadata** (title, abstract, keywords, contact) and **remove the demonstration layers** such as `topp:states` `[GSD/GeoServer/GeoServer - Running in production.md §"Personalize your server"]`; metadata here feeds `GEO-META-05` (service metadata).
- **Styles** in SLD (or GeoServer CSS) are validated against the schema in CI; label text uses the bilingual attributes (§4.8).

#### 5.2.2 Project structure and architecture

- **One workspace per domain and custodian**; one PostGIS store per workspace pointing at that domain's `pub_<domain>` schema under the `gs_reader` role (§4.7). Never point a store at `core` tables.
- **Layers are tables or views, not SQL views with parameters**, wherever possible (§5.2.5).
- **OGC API – Features first** for new feature services (`GEO-SVC-01`). In GeoServer 3.0 it is configured on the **Vector Services** page and shares service metadata and output formats with WFS `[GSD/GeoServer/GeoServer - OGC API Features and WFS (incl. axis order).md §"Service configuration"]`. **WMS 1.3.0 and WFS 2.0** are enabled only where a named client needs them (GEO-S §3.1); disable the other services (WCS, WPS, WMTS) unless needed.
- **Claim only the conformance classes you pass.** GeoServer lets each class be disabled; a disabled class is removed from the `conformance` document `[GSD/GeoServer/GeoServer - OGC API Features and WFS (incl. axis order).md §"Feature Service Conformances"]`. Enable `crsByReference` only when the service offers CRSs beyond CRS84 (then `GEO-SVC-02` applies); leave the **draft** classes (`ids`, `sortBy`, `propertySelection`, `search`), which are disabled by default (same section), off in production unless a D-18 accepts a draft standard.
- **Tile caching** with the bundled GeoWebCache for WMS layers, which GeoServer calls "the best way to increase performance" `[GSD/GeoServer/GeoServer - Running in production.md §"Cache your data"]`; cached tiles of Restricted layers are secured the same way as the layer (`GEO-SEC-02`).
- **Behind a reverse proxy** with the proxy base URL set, so capabilities documents report the public address `[GSD/GeoServer/GeoServer - Running in production.md §"Proxy your server"]`; the proxy terminates TLS and enforces rate limits (`GEO-SVC-08`, `GEO-SEC-05`).
- **Clustering** (several nodes) only with a shared, version-controlled configuration; each node identifiable in the GUI for support (industry practice).

#### 5.2.3 State and data

- **Read-only database credentials** for every store. GeoServer itself recommends that "any database access use datastore credentials providing read-only permissions" when data must not be modified `[GSD/GeoServer/GeoServer - Running in production.md §"Set security for data modification"]`.
- **WFS service level `Basic`** unless a D-18 approves transactions; transactions then need a separate store with a write role and the controls of §5.2.5 (`GEO-SVC-07`, `GEO-SEC-08`).
- **Connection pool** sized for the load and protected from stale connections: `max connections` below the database's per-role limit, `validate connections` on, a connection timeout (default 20 seconds), and a `fetch size` that is not too low (below 50 hurts) nor so high it exhausts memory `[GSD/GeoServer/GeoServer - PostGIS data stores, SQL views and connection pooling.md §"Connection pool options"]`.
- **`loose bbox` only for WMS-only stores.** It uses bounding boxes only and the manual says it "should not be set" when serving WFS with BBOX filtering `[GSD/GeoServer/GeoServer - PostGIS data stores, SQL views and connection pooling.md §"Using loose bounding box"]`. For a store that also serves features, leave it off, or a feature outside the requested area could be returned (`GEO-PRIV-05`).
- **Spatial index on every published table** (GeoServer "strongly recommend[s]" it) `[GSD/GeoServer/GeoServer - PostGIS data stores, SQL views and connection pooling.md §"Spatial indexing"]`; enforced in PostGIS CI (§5.1.7).
- **Primary keys exposed only when needed.** Exposing them is a convenience; updates to them through WFS-T "will be silently ignored" (same file, §"Primary keys"), so never use a public key value as an authorisation token.

#### 5.2.4 Calling the backend contract

GeoServer **is** a service contract for its clients. Its obligations:
- **OpenAPI.** The OGC API – Features module publishes an OpenAPI description of the service `[GSD/GeoServer/GeoServer - OGC API Features and WFS (incl. axis order).md §"Open API"]`. The kit's master contract is **OpenAPI 3.1** (`S3-API-01`, `GEO-SVC-04`): keep a 3.1 description in Git for each published service, compare it in CI with the document GeoServer generates, and fail on a difference in paths, parameters or `limit` maximum.
- **Axis order.** WFS 1.0 gives east/north; WFS 1.1 and 2.0 respect the EPSG definition, so `urn:ogc:def:crs:EPSG::4326` is latitude/longitude while `EPSG:4326` is treated as longitude/latitude `[GSD/GeoServer/GeoServer - OGC API Features and WFS (incl. axis order).md §"Axis ordering"]`. Keep the default `-Dorg.geotools.referencing.forceXY=true`, which GeoServer recommends `[GSD/GeoServer/GeoServer - OGC API Features and WFS (incl. axis order).md §"SRSList Axis Order"]`; state in the interface specification which CRS identifier each client must send; and run the known-point test against every service and version (`GEO-CRS-04`).
- **Paging and limits.** WFS 2.0 uses `count` (not `maxFeatures`) `[GSD/GeoServer/GeoServer - OGC API Features and WFS (incl. axis order).md §"Differences between WFS versions"]`; OGC API uses `limit`. Both have a configured maximum (`GEO-SVC-03`, §5.2.5).
- **Registration.** Each published service is registered in the Government API Catalogue through the integration platform (`GEO-SVC-09`); GeoServer's advice to publish capabilities documents and register with a catalogue `[GSD/GeoServer/GeoServer - Running in production.md §"Publish your server's capabilities documents"]` is met by that registration and by the ISO service metadata record (`GEO-META-05`).

#### 5.2.5 Security

GeoServer's defaults are open (§2). The kit closes them. Each row names the GEO-S requirement it meets.

| Rule | Setting (from the local manual) | Enforces |
|---|---|---|
| **Deny by default, then open Public layers** | `security/layers.properties` rules `workspace.layer.permission=role`; "If a user belongs to multiple roles, the **least restrictive** permission ... will apply", so roles are designed with that in mind `[GSD/GeoServer/GeoServer - Security.md §"Rules"]` | `GEO-SEC-02`; InfoSec 10.4.7 |
| **Hide what a user cannot read** | Catalog mode `hide` (default) or `mixed` for Restricted services, so layers the user cannot read are not in the capabilities `[GSD/GeoServer/GeoServer - Security.md §"Catalog Mode"]`; never `challenge` on a service whose layer names are themselves sensitive | `GEO-SEC-02`; `GEO-PRIV-09` |
| **Layer groups do not leak** | For WMS, only *Named tree* and *Container tree* groups restrict contained layers; *Single* groups "do not control layer access at all" `[GSD/GeoServer/GeoServer - Security.md §"Rules"]`. Restricted layers are never placed in a Single group | `GEO-SEC-02` |
| **Writes only for named roles** | `services.properties`: `wfs.Transaction=ROLE_<DOMAIN>_WRITE` `[GSD/GeoServer/GeoServer - Security.md §"Anonymous WFS access only for read-only operations"]`; with a WFS-T endpoint only on the internal gateway | `GEO-SEC-07`, `GEO-SEC-08` |
| **REST API admin-only** | `rest.properties`: `/rest/**;GET,POST,PUT,DELETE=ROLE_ADMINISTRATOR` `[GSD/GeoServer/GeoServer - Security.md §"Disabling anonymous access to services"]`; REST and the admin console reachable only from the management network | `GEO-SEC-09` |
| **Admin console off on public nodes** | `-DGEOSERVER_CONSOLE_DISABLED=true` on public-facing nodes; configuration is deployed by the pipeline `[GSD/GeoServer/GeoServer - Running in production.md §"Disable the GeoServer web administration interface"]` | `GEO-SEC-09` |
| **No root login; no keystore password file** | `GEOSERVER_ROOT_LOGIN_ENABLED=false` (root login is off by default and stays off) `[GSD/GeoServer/GeoServer - Security.md §"Root account"]`; `security/masterpw.info` removed (§4.5) | `GEO-SEC-09`; InfoSec 11.3.3.2 |
| **Default admin account** | The default `admin` password is changed before first start and the account disabled once named administrators exist, with MFA through the identity provider in front of the console | `GEO-SEC-09`; InfoSec 11.3.3.5 |
| **Users from the identity provider; passwords stored safely** | People sign in through the MCDA identity provider, so GeoServer stores no user passwords. GeoServer's own **Digest** is salted SHA-256 applied 100,000 times `[GSD/GeoServer/GeoServer - Security.md §"Digest"]`, which is not one of the algorithms `S3-SEC-28` lists, so a local user store is kept only for one break-glass administrator, with a D-18 and a password policy `[GSD/GeoServer/GeoServer - Security.md §"Password policies"]`. Store passwords use Strong PBE (§4.5) | `S3-SEC-28`; InfoSec 10.4.3 |
| **Environment not shown** | `GEOSERVER_MODULE_SYSTEM_ENVIRONMENT_STATUS_ENABLED` and `..._PROPERTY_STATUS_ENABLED` unset or `false`, because environment variables "can include sensitive information such as database passwords" `[GSD/GeoServer/GeoServer - Running in production.md §"Showing Environment Variables and Java System Properties"]` | `S3-SEC-20`; `S3-SEC-27` |
| **Resource limits** | Maximum features per WFS GetFeature, WMS memory and time limits, WPS limits, and the **control-flow** module for per-client limits `[GSD/GeoServer/GeoServer - Running in production.md §"Configure service limits"]` | `GEO-SEC-05`, `GEO-SVC-03`; `S3-SEC-16` |
| **Parameter validation in SQL views** | Avoid parametric SQL views; "improperly validated parameters open the risk of SQL injection". If one is unavoidable (D-18), every parameter has a strict validation regular expression that accepts only intended values (for example `^[\d\.\+-eE]+$` for numbers) `[GSD/GeoServer/GeoServer - PostGIS data stores, SQL views and connection pooling.md §"Parameterizing SQL Views"]`; `[GSD/GeoServer/GeoServer - PostGIS data stores, SQL views and connection pooling.md §"Parameters and validation"]` | `GEO-SEC-03`; InfoSec 10.4.5 |
| **XML external entities** | Keep the default restricted entity resolution (only the W3C, OGC and INSPIRE schema hosts); **never** `ENTITY_RESOLUTION_UNRESTRICTED=true`, which the manual calls "a security risk" `[GSD/GeoServer/GeoServer - Running in production.md §"External Entities Resolution"]` | `S3-SEC-08` (XML parsers disable external entities) |
| **Remote URLs in requests** | Enable **URL checks** with an allow-list for remote SLD, icons and `REMOTE_OWS_URL` `[GSD/GeoServer/GeoServer - Security.md §"URL Checks"]` | `S3-SEC-18` (no fetch of caller-supplied URLs without an allow-list) |
| **File-system sandbox** | `GEOSERVER_FILESYSTEM_SANDBOX` set to the data area, so administrators cannot browse the server's file system `[GSD/GeoServer/GeoServer - Security.md §"Setting up a system sandbox"]` | Least privilege (InfoSec 11.4) |
| **Browser security headers** | Keep `X-Frame-Options: SAMEORIGIN` and `nosniff` defaults; **enable HSTS** (`geoserver.hsts.shouldSetPolicy=true`; off by default) `[GSD/GeoServer/GeoServer - Running in production.md §"Strict-Transport-Security Policy"]`; keep the Content-Security-Policy and FreeMarker auto-escaping on (GetFeatureInfo HTML) `[GSD/GeoServer/GeoServer - Running in production.md §"FreeMarker Template Auto-escaping"]` | `S2-SEC-10` to `S2-SEC-12` |
| **Session cookies** | `HttpOnly` (default) and **`Secure`**, set by uncommenting `<secure>true</secure>` in `web.xml` `[GSD/GeoServer/GeoServer - Running in production.md §"Session Management"]`; login autocomplete off (`-Dgeoserver.login.autocomplete=off`) | `S2-SEC-14` |
| **CSRF** | Keep the admin CSRF filter on; allow-list only the MCDA's proxy domain with `GEOSERVER_CSRF_WHITELIST` `[GSD/GeoServer/GeoServer - Security.md §"CSRF Protection"]` | `S2-SEC-15` |
| **CORS by class** | Named origins for Restricted and Personal services; `*` only for Public read-only services, never with credentials | `GEO-SEC-06` |
| **Never disable a security filter chain** | Disabling security on a chain gives every matching request administrator privileges `[GSD/GeoServer/GeoServer - Security.md §"Disabling security"]` | `GEO-SEC-09` |
| **Generic exceptions** | No stack traces in OGC exceptions; the proxy strips `Server` and version headers | `GEO-SEC-04` |
| **Supported, patched versions** | Stable or maintenance series only; security releases applied within the D-10 remediation times | `GEO-SEC-11`; `S3-SEC-04` |

**Rule files (example).** Taken from the manual's own rule syntax; the role names are the project's:

```properties
# geoserver/data_dir/security/layers.properties  (GEO-SEC-02; D-12 header in workspaces/*/README.md)
mode=hide
*.*.r=ROLE_ADMINISTRATOR
*.*.w=ROLE_ADMINISTRATOR
health.facility_point.r=*
health.facility_catchment.r=ROLE_MOH_STAFF
health.*.w=NO_ONE
```

```properties
# geoserver/data_dir/security/services.properties  (GEO-SEC-07)
wfs.Transaction=ROLE_HEALTH_WRITE
wfs.LockFeature=ROLE_HEALTH_WRITE
wps.*=ROLE_ADMINISTRATOR
```

```properties
# geoserver/data_dir/security/rest.properties  (GEO-SEC-09)
/**;GET,POST,PUT,DELETE=ROLE_ADMINISTRATOR
```

The first two lines of `layers.properties` close the global default (the manual: if no global permission is given, "global permissions are assumed to allow read/write access" `[GSD/GeoServer/GeoServer - Security.md §"Rules"]`); `NO_ONE` is a role assigned to no user, so the rule grants nothing (the manual notes that a rule with roles linked to no user makes the operation accessible to no one except root `[GSD/GeoServer/GeoServer - Security.md §"OWS services"]`).

#### 5.2.6 Testing

| Level | Tool | What | Target |
|---|---|---|---|
| Conformance | **TEAM Engine** (OGC Validator or a local container) | OGC API – Features, WMS 1.3.0, WFS 2.0 suites for every class claimed | Pass for each claimed class, report filed in D-26 (GEO-S §5.1) |
| Security | Scripted requests per role and per route | Each layer read as anonymous, each role and an unlisted role, through **every** route (OGC API items, WFS GetFeature, WMS GetMap and GetFeatureInfo, tiles, capabilities) with the same result | `GEO-SEC-02`, `GEO-PRIV-05` |
| Limits | Load script | Requests above `limit`, huge `WIDTH`/`HEIGHT`, huge bbox are capped or refused | `GEO-SEC-05`, `GEO-SVC-03` |
| Hardening | DAST (with the written authorisation, `GEO-SEC-12`) and a configuration test | REST and console unreachable from the public network; XXE payload refused; remote SLD from an unlisted host refused; HSTS and `Secure` cookie present | `GEO-SEC-03`, `GEO-SEC-09` |
| Contract | OpenAPI diff, known-point test | §5.2.4 | `GEO-SVC-04`, `GEO-CRS-04` |
| Metadata | ISO 19139 validator | Service metadata record passes INSPIRE-MD Class 3 | `GEO-META-05` |

#### 5.2.7 Static analysis and lint configuration

No lint tool exists for the GeoServer data directory, so the pipeline runs **policy checks** over the configuration files (industry practice; each check cites the rule it guards):

```yaml
# geoserver/ci/policy.yml  — read by a small checker script; any match fails the build
forbidden:
  - file: "data_dir/security/**/*.xml"
    pattern: "plain:"                                  # plain-text passwords (§4.5)
  - file: "data_dir/security/**/*.xml"
    pattern: "crypt1:"                                 # Weak PBE (§4.5)
  - file: "data_dir/security/masterpw.info"            # keystore password file (§4.5)
    exists: true
  - file: "docker/jvm.options"
    pattern: "ENTITY_RESOLUTION_UNRESTRICTED=true"      # XXE (§5.2.5)
  - file: "docker/jvm.options"
    pattern: "STATUS_ENABLED=true"                      # env shown on status page (§5.2.5)
  - file: "data_dir/workspaces/**/datastore.xml"
    pattern: "<entry key=\"Loose bbox\">true</entry>"  # only allowed in stores listed as WMS-only (§5.2.3)
required:
  - file: "data_dir/security/layers.properties"
    pattern: "^\\*\\.\\*\\.r=ROLE_ADMINISTRATOR$"      # deny by default (§5.2.5)
  - file: "docker/jvm.options"
    pattern: "-Dgeoserver.hsts.shouldSetPolicy=true"
  - file: "docker/jvm.options"
    pattern: "-DGEOSERVER_CONSOLE_DISABLED=true"        # public nodes
  - file: "docker/web.xml"
    pattern: "<secure>true</secure>"
```

The JVM options checked above are the documented properties quoted in §5.2.5. **SLD styles** are validated against the OGC SLD schema; **SQL** in any SQL view is linted with the §5.1.7 SQLFluff configuration.

#### 5.2.8 Performance budgets

| Item | Budget (default; real figures in D-03) | How |
|---|---|---|
| WMS GetMap 256×256 or 512×512 tile (cached) | p95 ≤ 100 ms | GeoWebCache (§5.2.2) |
| WMS GetMap uncached | p95 ≤ 1 s | Simplified geometry per scale; spatial index |
| OGC API items page (≤ 1,000 features) | p95 ≤ 500 ms | `limit` maximum; PostGIS budget (§5.1.8) |
| Memory | No out-of-memory under the load test | Service limits (§5.2.5); `PARTIAL-BUFFER2` service strategy, the documented balance between buffering for proper OGC errors and speed `[GSD/GeoServer/GeoServer - Running in production.md §"Set a service strategy"]` |

Rasters are served as **Cloud Optimized GeoTIFF** or tiled, overviewed GeoTIFF (`GEO-FMT-05`); GeoServer's data guidance on choosing coverage formats and setting up GeoTIFF for fast rendering applies `[GSD/GeoServer/GeoServer - Running in production.md §"Setup Geotiff data for fast rendering"]`. Logging stays at the PRODUCTION profile because "Excessive logging may visibly affect the performance" `[GSD/GeoServer/GeoServer - Running in production.md §"Use production logging"]`.

#### 5.2.9 Accessibility

GeoServer output that people read must be accessible: the **HTML** representation of OGC API – Features (`GEO-SVC-01` requires it) and **GetFeatureInfo HTML** templates use headings, table headers and language attributes, in English and Kiswahili (`GEO-A11Y-01`, `GEO-A11Y-08`); **map prints and PDF exports** carry a title, alternative text and a data table (`GEO-A11Y-09`). These templates are checked with the same automated accessibility tool as the web frontend (2D), at release.

#### 5.2.10 Build, signing and release

- **Image:** the official GeoServer image or a build on a pinned, supported JRE (§3.2), with only the extensions recorded in D-18, the data directory and security files added at build or mounted read-only, scanned, given an SBOM and **signed**; the same signed image is promoted through test, UAT and production (the category CI/CD section).
- **Configuration release:** a tagged commit of the data directory, applied by the pipeline; the change ID in the tag (D-08).
- **Before publishing a service:** the GEO-S §5 pre-release checklist is signed, with the TEAM Engine reports attached.

#### 5.2.11 Upgrade policy and support windows

- Run the **stable** series; move to the next stable within its first maintenance months. The **maintenance** series is used only while an upgrade is prepared (§3.2).
- Before each upgrade, back up the data directory, upgrade a copy in test, and re-run TEAM Engine, the security route tests and the visual checks of the main styles.
- Java: stay on the LTS JREs GeoServer lists as supported (17 or 21); do not adopt a JRE marked "testing" in production `[GSD/GeoServer/GeoServer - Running in production.md §"Use supported JRE"]`.
- Read the release announcement for every patch: GeoServer marks security releases in its announcements (the 3.0.0 announcement is filed under "vulnerability"), and those patches fall under the D-10 remediation times (`GEO-SEC-11`).

### 5.3 MapLibre (GL JS for web and desktop; Native for Android and iOS)

MapLibre has two code bases with one style language: **MapLibre GL JS** (TypeScript, in browsers and in Electron or Tauri webviews) and **MapLibre Native** (C++ core with Android and iOS SDKs). Each subsection below gives the rules for both. The **page or app around the map** follows the category development playbook (2D for web, 5D for desktop, 1D for mobile); this section covers only the map.

#### 5.3.1 Language and style

- **Web:** TypeScript in strict mode, with the 2D ESLint configuration (§5.3.7). GL JS v6 is **ESM only**: import with `import {Map} from 'maplibre-gl'` (named exports), not a default export or a UMD global `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - v5-to-v6-migration-guide.md §"Imports"]`. Import the package's CSS with it, or controls and popups render wrongly `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS - docs index (install, CSP, workers).md §"MapLibre CSS"]`.
- **Mobile:** Kotlin (Android) and Swift (iOS) per 1D. Add the SDK as `implementation 'org.maplibre.gl:android-sdk:<version>'` `[GSD/MapLibre/Native-Mobile/MapLibre Native Android - guides (getting started, configuration, location, GeoJSON).md §"Quickstart"]` and, on iOS, through Swift Package Manager from the `maplibre-gl-native-distribution` package `[GSD/MapLibre/Native-Mobile/MapLibre Native iOS - guides (getting started, Info.plist keys, location privacy, offline, GeoJSON, tiles).md §"Add MapLibre Native as a dependency"]`, with an exact version in both cases (§4.6).
- **Styles** are JSON documents in Git following the Style Specification: root properties, `sources` and `layers` `[GSD/MapLibre/Style-Specification/MapLibre Style Specification (root, sources, layers, expressions).pdf, p.1]`; `[GSD/MapLibre/Style-Specification/MapLibre Style Specification (root, sources, layers, expressions).pdf, p.24]`. Data-driven styling uses **expressions** `[GSD/MapLibre/Style-Specification/MapLibre Style Specification (root, sources, layers, expressions).pdf, p.119]`, never code that rewrites the style at run time for each feature.
- **Coordinates are `[longitude, latitude]`** in every MapLibre API (the quick start's `center: [0, 0] // starting position [lng, lat]`) `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS - docs index (install, CSP, workers).md §"Quickstart"]`, as in GeoJSON (`GEO-FMT-02`). Name variables `lngLat` and use the library's `LngLat` type, so a swapped pair is visible in review (`GEO-CRS-04`).
- **Web Mercator is for display only.** MapLibre draws in Web Mercator (or a globe) by default. It can register a custom planar CRS with a quad tile grid, one CRS per map and no globe `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - custom-crs.md §"What is supported"]`. Measurements shown to users (distance, area) are computed by the backend in the storage CRS or on `geography` (§5.1.1; `GEO-CRS-03`, `GEO-CRS-08`), not from screen coordinates.
- **No Mapbox packages or tokens.** MapLibre needs no access token; Mapbox GL JS v2 and later is proprietary `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - mapbox-migration-guide.md §"Background: the fork"]`.

#### 5.3.2 Project structure and architecture

- **One map component per front end** (`src/map/map-view.*`, §4.1) creates and destroys the map. Other components talk to it through props or a small interface (select a feature, set a filter, fit bounds), never by reaching into the map instance. The **feature list** (the text alternative) is a sibling that receives the same data (§5.3.9).
- **Web, bundler setup:** with a bundler the worker file is self-hosted and same-origin; `setWorkerUrl()` is only for bundler setups that need an explicit path `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - v5-to-v6-migration-guide.md §"\`setWorkerUrl()\` is bundler-only"]`. No production page imports MapLibre from a CDN (§2).
- **Server-side rendering (Next.js, Nuxt):** the map component is client-only (dynamic import without SSR), because the library needs a browser and WebGL2 (industry practice; 2D framework sections).
- **Desktop:** in Electron or Tauri the map runs in the renderer or webview with the same rules as the web, plus the desktop shell's isolation rules (5D); tiles for offline use come from a local PMTiles or MBTiles file in the app's data folder, not from a local HTTP server open to other processes (industry practice).
- **Mobile:** a single map screen or fragment owns the `MapView` lifecycle (start, stop, low memory), as the Android quickstart shows `[GSD/MapLibre/Native-Mobile/MapLibre Native Android - guides (getting started, configuration, location, GeoJSON).md §"Quickstart"]`. Offline regions are managed by one repository class (§5.3.3).
- **Sources:** tiled sources (vector, raster) are described by a TileJSON URL or a `tiles` array `[GSD/MapLibre/Style-Specification/MapLibre Style Specification (root, sources, layers, expressions).pdf, p.3]`, all on the MCDA's own hosts (`GEO-SDI-06`; §3.3 item 4). Each source carries its **attribution** and a **`maxzoom`** that matches the data `[GSD/MapLibre/Style-Specification/MapLibre Style Specification (root, sources, layers, expressions).pdf, p.7]`; attribution meets the licence and conditions of use of each dataset (`GEO-META-02`).

#### 5.3.3 State and data

- **Data comes from the backend contract**, never bundled into the build unless it is Public reference data with a version (for example simplified county boundaries).
- **Large data:** do not load large GeoJSON into the client. The guide's options in the kit's order of preference: **vector tiles** served from the server `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - large-data.md §"Tiling on the server"]`; GeoJSON loaded **from a URL** rather than inlined in code `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - large-data.md §"Store GeoJSON at URL"]`; **clustering** of points `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - large-data.md §"Cluster"]`; unused properties removed `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - large-data.md §"Removing unused properties"]` (which also serves minimisation, `GEO-PRIV-02`).
- **Coordinate precision:** the guide notes about 6 decimals is enough (around 1 cm) `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - large-data.md §"Reduce precision of coordinates"]`; the kit's exchange rule is also 6 decimals, which GEO-S puts at about 10 cm, the more accurate figure (`GEO-FMT-03`), and person-related points are coarser or aggregated before they reach the client (`GEO-PRIV-04`). **Hiding data in the style is not access control:** a feature that is in a tile or GeoJSON response has been disclosed even if no layer draws it (`GEO-PRIV-05`).
- **Feature properties:** v6 keeps nested objects and arrays as real objects in events and `queryRenderedFeatures`, so remove any `JSON.parse` of them `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - v5-to-v6-migration-guide.md §"Nested GeoJSON properties"]`. Treat every property as untrusted text (§5.3.5).
- **Feature state and IDs:** use `promoteId` on vector sources to key feature state on a stable attribute `[GSD/MapLibre/Style-Specification/MapLibre Style Specification (root, sources, layers, expressions).pdf, p.7]`; the same ID links a feature on the map to its row in the feature list.
- **Mobile offline packs:** downloaded per region with a size limit and expiry; the offline database is excluded from iCloud backup through `NSURLIsExcludedFromBackupKey` on its folder `[GSD/MapLibre/Native-Mobile/MapLibre Native iOS - guides (getting started, Info.plist keys, location privacy, offline, GeoJSON, tiles).md §"MLNOfflineStorageDatabasePath"]`; on Android the equivalent backup rules exclude it (`S1-SEC-05`). Offline packs hold only Public or the user's own authorised data; packs with Restricted data are encrypted at rest and deleted at sign-out (`S1-SEC-02`).
- **The user's own location** is held in memory only, unless a feature in D-03 needs it stored, which needs a lawful basis and a DPIA (`GEO-PRIV-01`, `GEO-PRIV-06`).

#### 5.3.4 Calling the backend contract

- **Feature data** comes from OGC API – Features `items` with `limit` and `bbox` (`GEO-SVC-01`, `GEO-SVC-03`), from vector tiles, or from WMS images, all as documented in the OpenAPI 3.1 contract (`GEO-SVC-04`). The client sends `bbox` in CRS84 order (minLon, minLat, maxLon, maxLat).
- **GeoJSON sources** that are loaded by URL must come from the same domain or a host with CORS enabled `[GSD/MapLibre/Style-Specification/MapLibre Style Specification (root, sources, layers, expressions).pdf, p.17]`; Restricted services allow only the app's origin (`GEO-SEC-06`).
- **Authenticated tile and feature requests** use the web app's session (2D: cookie through the BFF) or, on mobile, a short-lived token added in the request hook, never a long-lived key in the tile URL (`GEO-SEC-10`; InfoSec 10.4.4). Restricted tiles are never put in a shared HTTP cache (`Cache-Control: private`).
- **Errors:** a failed tile or feature request shows a non-blocking message and keeps the feature list usable (§4.4); retries use back-off.
- **Contract tests:** the known-point test (§5.1.4) is run from the client side too: the county headquarters point appears in the right place on a rendered test map and in the list with the right coordinates.

#### 5.3.5 Security

| Rule | How | Enforces |
|---|---|---|
| **Self-host library, worker, styles, glyphs, sprites, tiles** | Pinned package from the lockfile; same-origin worker; no third-party CDN or demo style in production (§2) | `S2-SEC-25`, `S2-SEC-26`; `GEO-SDI-06`, `GEO-SEC-10` |
| **Strict CSP that still lets the map run** | Self-hosted worker: `worker-src 'self'; img-src data: blob: 'self';` `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS - docs index (install, CSP, workers).md §"CSP Directives"]`. `blob:` in `worker-src` is needed only when MapLibre loads cross-origin from a CDN `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - v5-to-v6-migration-guide.md §"CSP directives"]`, which the kit does not allow. `connect-src` lists only the MCDA's tile, style and API hosts | `S2-SEC-08` |
| **Trusted Types** | Call `setTrustedTypesPolicy` before creating a map, with a policy that only allows same-origin script URLs, as the docs show `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS - docs index (install, CSP, workers).md §"CSP Directives"]`; available from 6.19.0 | `S2-SEC-09` |
| **No raw HTML from data** | `Popup.setHTML` "assigns its argument as is" (same section), so it is a DOM sink: build popups with `setDOMContent` or `setText` and framework components; if `setHTML` is unavoidable, pass sanitised `TrustedHTML`. Feature properties are attacker-controlled input | `S2-SEC-05`; InfoSec 10.4.5 |
| **Remote style or tile URLs from users** | Not allowed: the app chooses from its own list of styles and sources | `S3-SEC-18` (allow-list) |
| **Location permission only when used** | Web: `navigator.geolocation` only after the user presses a "Near me" or "Locate" control, never on load. Android: `ACCESS_COARSE_LOCATION` always and `ACCESS_FINE_LOCATION` "only if your app benefits from precise location access" `[GSD/MapLibre/Native-Mobile/MapLibre Native Android - guides (getting started, configuration, location, GeoJSON).md §"LocationComponent"]`. iOS: `NSLocationWhenInUseUsageDescription` with a real purpose in English and Kiswahili, `NSLocationDefaultAccuracyReduced` = true, and precise location requested temporarily with `MLNAccuracyAuthorizationDescription` `[GSD/MapLibre/Native-Mobile/MapLibre Native iOS - guides (getting started, Info.plist keys, location privacy, offline, GeoJSON, tiles).md §"User Location & Location Privacy"]`. No background location without a D-18 and a DPIA | `GEO-PRIV-06`; `S1-PRV-01`; `S1-STORE-08`; [DPA s.25, p.18] |
| **No secrets in the client** | Only restricted public keys, recorded in D-14 (§4.5) | `GEO-SEC-10` |
| **WebGL2 failure handled** | Catch the `GPUInitializationError` the `Map` constructor throws without WebGL2 `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - v5-to-v6-migration-guide.md §"WebGL2 is now required"]` and show the feature list and a static map image instead | Availability; `GEO-A11Y-01` |
| **Photos with location** | Images uploaded from a map feature have GPS metadata removed unless the location is the point of the upload and the DPIA covers it | `S2-PRV-12`; `GEO-PRIV-08` |
| **Logs and analytics** | No coordinates, no user position (§4.4) | `S1-SEC-04`; `S3-OPS-04` |

#### 5.3.6 Testing

| Level | Tool | What | Target |
|---|---|---|---|
| Style validation | The Style Specification validator in the `@maplibre/maplibre-gl-style-spec` package (industry practice) | Every style in `styles/` is valid version 8; every source URL is on the allow-list; every layer's `source` exists | 100% of styles |
| Unit | Vitest or Jest (web); JUnit (Android); XCTest (iOS) | Map wrapper logic: filter building, selection sync between map and list, bbox and `lngLat` order, translation keys for labels, permission flow (no geolocation call before the user acts) | ≥ 80% line coverage of `src/map/` excluding generated code (2D, 1D targets) |
| Component | Testing Library with the map mocked; the list tested in full | Keyboard operation of the list and map controls; focus order; screen-reader names | All map controls (`GEO-A11Y-02`, `GEO-A11Y-03`) |
| Visual | Playwright screenshots (web), Paparazzi/Roborazzi or snapshot tests (mobile), on self-hosted fixture tiles | Main styles at 3 zoom levels, light and high-contrast; known-point marker position | Reviewed differences only |
| Accessibility | axe-core in CI (web) and the platform accessibility scanners (mobile), then a manual screen-reader and keyboard check before release | GEO-S §4.8 rows | No serious or critical issue |
| Security | CSP report-only run in the E2E suite; a test that a property containing `<img onerror>` renders as text in a popup | §5.3.5 | No CSP violation; no script execution |
| Performance | Lighthouse or WebPageTest on a mid-range Android phone profile | §5.3.8 | Budgets met |

#### 5.3.7 Static analysis and lint configuration

**Web:** the 2D flat config (typescript-eslint `strictTypeChecked` and `stylisticTypeChecked`, 2D §4.4) applies unchanged. The map folder adds rules that block the mistakes in §10 (industry practice; standard ESLint core rules):

```js
// eslint.config.mjs — map additions on top of the 2D base config
export default [
  // ...2D base config
  {
    files: ['src/**/*.{ts,tsx,vue}'],
    rules: {
      'no-restricted-imports': ['error', {
        paths: [
          { name: 'mapbox-gl', message: 'Proprietary licence; use maplibre-gl (GEO-D §3.1).' },
          { name: '@mapbox/mapbox-gl-draw', message: 'Needs a D-18 (GEO-D §4.6).' },
        ],
      }],
      'no-restricted-syntax': ['error',
        { selector: "CallExpression[callee.property.name='setHTML']",
          message: 'Popup.setHTML is a DOM sink; use setDOMContent or setText (GEO-D §5.3.5, S2-SEC-05).' },
        { selector: "MemberExpression[object.name='navigator'][property.name='geolocation']",
          message: 'Geolocation only in src/map/locate-control.* after a user action (GEO-PRIV-06).' },
        { selector: "Literal[value=/demotiles\\.maplibre\\.org|unpkg\\.com|api\\.mapbox\\.com/]",
          message: 'Third-party map host; self-host (GEO-SDI-06, GEO-SEC-10).' },
      ],
    },
  },
  { files: ['src/map/locate-control.*'], rules: { 'no-restricted-syntax': 'off' } },
];
```

**Mobile:** detekt or Android Lint and SwiftLint per 1D; Android Lint's permission checks flag a fine-location permission that is not justified in the manifest review. A CI check fails the build if `ACCESS_BACKGROUND_LOCATION` appears without a D-18 reference in the manifest comment, or if `Info.plist` contains `NSLocationAlwaysAndWhenInUseUsageDescription` without one (industry practice).

**Styles:** the style validator (§5.3.6) plus a **contrast check** of the style's paint colours against the background layers in each theme, failing below 3:1 for symbols and boundaries and 4.5:1 for text halos (`GEO-A11Y-05`; industry practice: a short script over the style JSON).

#### 5.3.8 Performance budgets

| Item | Budget (default; set the real figures in D-03) | How |
|---|---|---|
| Map library JS (web) | Loaded only on pages with a map (route-level code split); counted in the 2D page budget | Dynamic import of the map component |
| Time to first map render | ≤ 2.5 s on a mid-range Android phone on a 4G profile, matching the LCP budget of 2D | Vector tiles; small style; few fonts |
| Vector tile size | ≤ 500 KB per tile (≤ 200 KB preferred) | Server tiling; per-zoom simplification |
| GeoJSON in one response | ≤ 1 MB; above that, use tiles | `GEO-SVC-03`; large-data guide |
| Frame rate during pan and zoom | 60 fps target, ≥ 30 fps minimum on the reference device | Fewer layers; clustering; `maxzoom` on GeoJSON sources (the guide suggests about 12 for most point sources) `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - large-data.md §"Max Zoom Level"]` |
| Offline pack (mobile) | Size shown before download; default limit set per app in D-03 | Region and zoom range limits |

#### 5.3.9 Accessibility

The local MapLibre documents do not cover accessibility; the rules below are GEO-S §4.8 applied to MapLibre code (industry practice for the techniques).
- **Text alternative:** the map container has an accessible name and a short description, and a **visible link or tab to the feature list**; the list shows the same features with name, type and location in words (county, ward, address), sortable and filterable (`GEO-A11Y-01`).
- **Two-way sync:** selecting a row highlights the feature (feature state through `promoteId`, §5.3.3) and selecting a feature focuses its row.
- **Keyboard:** the canvas is focusable and supports arrow-key pan and `+`/`-` zoom; visible buttons also do zoom, pan and "reset view", so nothing needs dragging (`GEO-A11Y-02`, `GEO-A11Y-03`). Scroll-zoom is not captured while a keyboard or screen-reader user moves through the page.
- **Focus not obscured; pop-ups dismissible:** popups and side panels do not cover the focused control (`S2-A11Y-01`), and pop-ups are dismissible, hoverable and persistent (`GEO-A11Y-06`). Controls are at least 24 × 24 CSS pixels with accessible names (`GEO-A11Y-04`).
- **Colour and contrast:** the style meets the checks in §5.3.7; categories differ by icon shape or pattern as well as colour; a high-contrast style is offered (`GEO-A11Y-05`).
- **Text size and reflow:** labels and controls scale with the user's text size (rem units on web; Dynamic Type and font scale on mobile); the map page reflows at 320 CSS pixels with the list still usable (`GEO-A11Y-07`).
- **Language:** labels in English and Kiswahili, chosen from the user's language setting (§4.8; `GEO-A11Y-08`).
- **Mobile:** TalkBack and VoiceOver reach every control and the list (KS 2952 clause 12; 1D accessibility section).

#### 5.3.10 Build, signing and release

- **Web and desktop:** the map is part of the front-end build and is released with it (P2 §17, P5 §20): lockfile install, build, SBOM, signed artefact or signed installer. Styles, sprites and glyph ranges are built from `src/map/styles/` and published to the MCDA's static host with content hashes and long cache times.
- **Mobile:** part of the signed app bundle (P1 §15, §16). Store listings declare location use exactly as the app does it (Play Data safety form; App Store privacy details) (`S1-STORE-08`).
- **Tiles:** vector tile sets (PMTiles or a tile server cache) are built in the data pipeline from PostGIS with a version and date, checked against the GEO-S §5 checklist for the layers they contain, and published with the release record.
- **Release check:** the D-17 entry for the map is current; the GEO-S §5 accessibility items (rows for `GEO-A11Y-01` to `-09`) are signed.

#### 5.3.11 Upgrade policy and support windows

- **No LTS**: fixes and security patches go only into the latest minor, so stay within one minor of the latest (§3.2) and apply security fixes within the D-10 remediation times (`GEO-SEC-11`). For example 6.4.1 fixed a DOM sanitisation issue and 6.19.0 added `setTrustedTypesPolicy` (GL JS release notes, §3.2).
- **Major upgrades** (GL JS 7, Native Android 14, iOS 8) follow the migration guide of that version. The v5 to v6 guide is the model: ESM-only imports, worker URL handling, CSP changes, nested properties, WebGL2 required, and `map.transform` removed `[GSD/MapLibre/GL-JS-Web/MapLibre GL JS guide - v5-to-v6-migration-guide.md §"\`map.transform\` was removed"]`. Plan each item as a task, re-run the visual and accessibility tests and update the CSP.
- **Never use `@latest`** or a semver range from a CDN (the quick start's `^6.3.0` is for demos, §2); the version comes from the lockfile.
- **iOS 7.x is new** (§3.2): read the iOS changelog before the first build and record any behaviour change in D-18.

---

## 6. CI gates per framework

The spatial checks run **inside the category's own pipeline**, at the stage named in the category CI/CD section (P1 §15, P2 §17, P3 §17, P4 §17, P5 §20, P6 §23, P7 §26): lint and header first, then tests, then contract, then SAST, SCA and container scans, then SBOM, then signing and provenance, then deploy, DAST and promotion of the same artefact (P3 §17 order). Each table lists only what this file adds or how a common stage runs for that stack. "Fails when" is the condition that stops the merge or the release.

### 6.1 PostGIS

| # | Stage | Command (example) | Fails when | Requirement |
|---|---|---|---|---|
| 1 | Lint and header | `sqlfluff lint db/` with §5.1.7 config; header check script over `db/**/*.sql` | Any lint violation; blocked word outside DBA folders; missing D-12 header | Std p.142; `GEO-CRS-05` |
| 2 | Migrate | Apply all migrations to an empty database from the pinned image, then to a copy of the previous release's schema | A migration fails; a non-reversible change without the expand/contract plan | P3 §6.2 |
| 3 | Schema checks | §5.1.7 SQL checks | Any row returned (SRID 0, generic geometry, missing spatial index, missing validity check) | `GEO-CRS-01`, `GEO-FMT-01` |
| 4 | Unit tests | `pg_prove db/tests/` | Any pgTAP failure; a publication view or function without tests | D-15; P3 §6.3 |
| 5 | Role tests | Role-switch script (§5.1.6) | A role reads or writes beyond D-45 | `GEO-SEC-02`, `GEO-SEC-07` |
| 6 | CRS tests | Control-point tests | Outside the stated accuracy; PROJ or EPSG version changed without a custodian sign-off | `GEO-CRS-05`, `GEO-CRS-08` |
| 7 | Image scan and SBOM | Container scan of the database image; CycloneDX SBOM incl. GEOS, PROJ, GDAL | Critical or high finding without D-18 exception; SBOM missing a component | `GEO-SEC-11`; `S2-SEC-28` |
| 8 | Sign and provenance | Sign the image and SBOM (cosign); SLSA provenance | Unsigned artefact | `S2-SEC-29`; P3 §17 |
| 9 | Promote | Same signed image and migrations; DBA approval for production | Missing DBA approval | Std p.141; P3 §17 |

### 6.2 GeoServer

| # | Stage | Command (example) | Fails when | Requirement |
|---|---|---|---|---|
| 1 | Policy and header | §5.2.7 policy checker; header check over `workspaces/*/README.md`; SLD schema validation | Any forbidden pattern; required setting missing; invalid SLD; missing header | §5.2.5 rows |
| 2 | Build image | Pinned base and JRE, listed extensions only | An extension not in D-18; a community module | §4.6 |
| 3 | Start and smoke | Start the image with the data directory against the test database | Startup error; a layer fails to load | `GEO-SVC-08` |
| 4 | Conformance | TEAM Engine suites for each claimed service and class | Any failure in a claimed class | GEO-S §5.1; `GEO-SVC-01`, `GEO-SVC-02` |
| 5 | Contract | OpenAPI 3.1 diff against the generated document; known-point test | Unapproved difference; wrong axis order | `GEO-SVC-04`, `GEO-CRS-04` |
| 6 | Security routes | Per-role, per-route requests (§5.2.6) | Any route returns data a role must not see | `GEO-SEC-02`, `GEO-PRIV-05` |
| 7 | Image scan and SBOM | Container scan; CycloneDX SBOM incl. GeoTools, GeoWebCache, extensions | Critical or high finding without D-18 exception | `GEO-SEC-11` |
| 8 | Sign and provenance | cosign; SLSA provenance | Unsigned image | `S2-SEC-29` |
| 9 | DAST (test environment) | Authorised scan (`GEO-SEC-12`) with OGC request templates; header check (HSTS, `Secure` cookie) | High finding; REST or console reachable from the public network | `GEO-SEC-09`, `GEO-SEC-03` |
| 10 | Release gate | GEO-S §5 pre-release checklist signed; metadata record validated | Unsigned checklist; invalid ISO metadata | GEO-S §5; `GEO-META-05` |

### 6.3 MapLibre

| # | Stage | Command (example) | Fails when | Requirement |
|---|---|---|---|---|
| 1 | Lint and type check | ESLint (2D config + §5.3.7 rules), `tsc --noEmit`; detekt/Android Lint; SwiftLint | Any error; restricted import, `setHTML`, third-party map host, unapproved geolocation call | `S2-SEC-05`; `GEO-SEC-10`; `GEO-PRIV-06` |
| 2 | Style checks | Style validator; contrast script; source allow-list check | Invalid style; contrast below 3:1 or 4.5:1; source host not allowed | `GEO-A11Y-05`; `GEO-SDI-06` |
| 3 | Unit and component tests | Vitest/Jest; JUnit; XCTest | Failure; coverage of `src/map/` below target | §5.3.6 |
| 4 | Accessibility | axe-core in E2E; mobile scanners | Serious or critical issue | `GEO-A11Y-01` to `-06`; `S2-A11Y-01` |
| 5 | Visual | Screenshot comparison on fixture tiles | Unreviewed difference | §5.3.6 |
| 6 | Dependency audit | npm audit or equivalent; Gradle and SwiftPM audit | Critical or high without D-18 exception; `maplibre-gl` not exactly pinned; a Mapbox package present | `S2-SEC-26`; `GEO-SEC-11` |
| 7 | Permissions | Manifest and `Info.plist` check (§5.3.7) | Background or fine location without D-18; missing purpose string | `S1-STORE-08`; `GEO-PRIV-06` |
| 8 | SBOM, sign | CycloneDX incl. style, sprite and font assets; signed bundle or app | SBOM missing assets; unsigned artefact | `S2-SEC-28`, `S2-SEC-29` |
| 9 | CSP check | E2E in CSP report-only and then enforce mode | Any violation from map code | `S2-SEC-08`, `S2-SEC-09` |

---

## 7. Code review checklist per framework

The reviewer ticks each item in the pull request (D-16). The category development playbook's own checklist applies as well.

### 7.1 PostGIS

- [ ] D-12 header complete, with the CRS named in words and the change ID (§4.2).
- [ ] Every geometry column typed with geometry type and SRID; no SRID 0 (§5.1.1; `GEO-CRS-01`).
- [ ] Storage CRS is the one in D-04; transformations only at I/O and with the registered transformation (`GEO-CRS-02`, `GEO-CRS-05`).
- [ ] Validity check constraint on lines and polygons; repair path logged (§5.1.3; `GEO-FMT-01`).
- [ ] Spatial index on each geometry column; index-aware predicates (`ST_DWithin`, not `ST_Distance <`) (§5.1.1, §5.1.8).
- [ ] Measurements on the projected CRS or `geography`, never degrees or Web Mercator (`GEO-CRS-08`).
- [ ] No string-built SQL; any dynamic SQL uses `format('%I', ...)` and is DBA-reviewed (`GEO-SEC-03`).
- [ ] Grants only through `db/grants/`; GeoServer and API roles read only `pub_` views (§4.7; `GEO-SEC-07`).
- [ ] Personal locations: lawful basis recorded, generalised or aggregated before publication, retention date set (`GEO-PRIV-01`, `-02`, `-04`).
- [ ] pgTAP tests for each new view or function; role tests updated.
- [ ] No removed functions (`ST_MemCollect`); no `ST_SetSRID` used to "fix" a CRS.

### 7.2 GeoServer

- [ ] Change made in Git and deployed by pipeline, not in the console (§5.2.1).
- [ ] Store points at a `pub_` schema with the read-only role; `loose bbox` off unless WMS-only (§5.2.3).
- [ ] `layers.properties` still denies by default; the new layer has the right publication class and role (`GEO-SEC-02`).
- [ ] No layer of a Restricted class in a *Single* layer group (§5.2.5).
- [ ] WFS level Basic, or a D-18 for transactions with a write role (`GEO-SEC-08`).
- [ ] Service limits set for the new layer or service (`GEO-SEC-05`).
- [ ] No parametric SQL view, or each parameter has a strict validation regex and a D-18 (`GEO-SEC-03`).
- [ ] Only conformance classes that pass TEAM Engine are enabled; draft classes off (§5.2.2).
- [ ] Service and layer metadata in English and Kiswahili; ISO metadata record updated (`GEO-META-05`, `GEO-A11Y-08`).
- [ ] No `plain:` or `crypt1:` passwords; no secrets in the data directory (§4.5).

### 7.3 MapLibre

- [ ] D-12 header in the component and in the style `metadata` (§4.2); D-17 entry current.
- [ ] `maplibre-gl` and Native SDKs pinned exactly; no Mapbox packages; no CDN or demo style (§5.3.1, §5.3.5).
- [ ] All sources on MCDA hosts; attribution present (§5.3.2; `GEO-SDI-06`, `GEO-META-02`).
- [ ] No `Popup.setHTML` with feature data; feature properties treated as untrusted (§5.3.5).
- [ ] CSP and Trusted Types policy unchanged or updated with review (§5.3.5).
- [ ] Location requested only after a user action; coarse by default; purpose strings in English and Kiswahili (`GEO-PRIV-06`).
- [ ] No coordinates or user position in logs or analytics (§4.4).
- [ ] Only data the user may see reaches the client; no hiding by style (`GEO-PRIV-05`).
- [ ] Feature list updated with the map; keyboard controls; contrast checks pass (§5.3.9; `GEO-A11Y-01` to `-05`).
- [ ] `[lng, lat]` order used consistently (`GEO-CRS-04`).
- [ ] WebGL2 failure path shows the list (§5.3.5).

---

## 8. Evidence

Evidence is the D-document set the category playbook defines; this table lists what spatial code must add.

| D-doc | What the spatial code contributes | Who files it |
|---|---|---|
| **D-12** Source code with module headers | Headers in SQL, GeoServer workspace READMEs, styles and map components (§4.2); the header check output from CI (§6) | Developers; Team Lead checks |
| **D-14** Hard-coding approvals | Every literal SRID outside a typmod, every typed-in class list, every restricted public key, every map default that is not configuration (§4.10) | BA approves; developer records |
| **D-15** Unit test records | pgTAP results; role and CRS tests; map unit and component test results; coverage of `src/map/` | CI artefacts, kept with the release |
| **D-16** Code walkthrough records | The §7 checklists ticked in each pull request; DBA review of functions and grants; GIS specialist review of CRS changes | Team Lead, DBA, GIS specialist |
| **D-17** Client-side code approvals | One entry per map client (§3.3 item 3) | Application Architect approves |
| **D-18** Deviations and ADRs | Spatial stack, stored-procedure rule, tile sources, transactional WFS, extensions, older versions (§3.3) | Head of ICT decides |
| **D-26** Test results | TEAM Engine reports; security route tests; DAST report; rejected-geometry log (GEO-S §5.1) | QA |
| **D-04 / D-05** Design | CRS profile and transformation register (from GEO-S); style and map design (D-05 UI-*) | Architect, GIS specialist |

**Traceability to D-03.** Every spatial requirement in D-03 (for example "show facilities within 5 km of a point", "publish ward boundaries as WFS") is traced to the module headers that implement it (`Requirements:` field), to the tests that check it (`Unit tests:` field; D-15 IDs) and to the GEO-S IDs it falls under. The release traceability matrix (master §6; the category's D-03/D-15 matrix) gets one row per spatial requirement with: D-03 ID → GEO-S IDs → modules (SQL, GeoServer layer, style, component) → tests (UT, RT) → evidence (D-26 report). A spatial requirement with no test, or a published layer with no D-03 requirement, blocks the release.

---

## 9. Code-level Definition of Done

A spatial change is done when **all** of these hold, in addition to the category's DoD (P1 §19, P2 §21, P3 §21, P4 §22, P5 §24, P6 §27, P7 §30):

1. The code has a complete D-12 header, the change ID and the D-03 requirement IDs (§4.2).
2. All §6 checks for the stacks touched pass in CI; nothing is skipped or marked "allowed to fail".
3. The §7 checklist is ticked by the reviewer, with DBA and GIS specialist sign-off where §4.1 requires it.
4. Every geometry has a declared CRS from the D-04 profile; transformations use the registered transformation; the known-point test passes on every interface touched (`GEO-CRS-01` to `-05`).
5. New or changed published layers: publication class set, security rules and limits set, metadata record updated, TEAM Engine run for the claimed classes (GEO-S §5).
6. Personal location data: lawful basis and DPIA reference recorded; generalisation or aggregation applied before release; nothing personal in logs (`GEO-PRIV` rows).
7. Map interfaces: feature list, keyboard operation, contrast and bilingual labels pass (`GEO-A11Y` rows).
8. D-14 entries exist for any hard-coded value; D-17 or D-18 entries exist for any client-side code or deviation.
9. SBOM includes the changed spatial components and assets; artefacts are signed.
10. Tests and evidence (D-15, D-26) are filed with the release, and the traceability matrix row is complete (§8).

---

## 10. Common mistakes

| Mistake | What goes wrong | Do this instead |
|---|---|---|
| Geometry column without SRID (`geometry` or SRID 0) | Mixed-SRID errors, wrong transformations, GeoServer guesses the CRS | Typed column `geometry(Point, <srid>)` (§5.1.1) |
| `ST_SetSRID` used to "fix" coordinates in the wrong CRS | Features shift by up to hundreds of metres | `ST_Transform` with the registered transformation; `ST_SetSRID` only to label correctly-known data |
| Distances and areas computed in EPSG:4326 or 3857 | Results in degrees, or distorted near the poles and far from the equator | Projected storage CRS or `geography` (`GEO-CRS-08`) |
| `ST_Distance(a, b) < 5000` in a `WHERE` clause | Full table scan | `ST_DWithin(a, b, 5000)` (§5.1.1) |
| Using `&&` as if it were `ST_Intersects` | Too many results (bounding boxes only) | `ST_Intersects` or other named predicates |
| Swapped latitude and longitude | Points in the Indian Ocean or another country | `[lng, lat]` everywhere in code; known-point test on every interface (`GEO-CRS-04`) |
| GeoServer left at its defaults | Anonymous users read every layer and call every operation | Deny by default (§5.2.5) |
| Editing production GeoServer in the console | Unreviewed, unlogged, lost at next deployment | Git and pipeline only; console disabled on public nodes |
| Parametric SQL view without validation regex | SQL injection | Plain views; strict regex and D-18 if unavoidable |
| `loose bbox` on a WFS store | Features outside the requested area returned | Leave it off for feature services |
| Hiding a Restricted layer with the style or a client filter | The data still reaches the client | Server-side authorisation per route (`GEO-PRIV-05`) |
| Loading MapLibre or a demo style from a public CDN | Supply-chain risk; third-party sees users' map views | Self-host from the lockfile (§5.3.5) |
| `Popup.setHTML` with feature properties | Stored XSS through data | `setDOMContent`/`setText` (§5.3.5) |
| Asking for precise or background location on app start | Store rejection; disproportionate processing of personal data | Coarse, on user action, with purpose strings (`GEO-PRIV-06`) |
| Map with no text alternative | Fails WCAG 2.2 AA; blind users cannot use the service | Synchronised feature list (`GEO-A11Y-01`) |
| Very large GeoJSON sent to the browser | Slow or crashing pages on low-end phones | Vector tiles, clustering, `limit` (§5.3.3) |
| Copying the workshop's `trust`, MD5 or Blowfish examples | Weak authentication and crypto | SCRAM-SHA-256, `hostssl`, AES with a key outside the database (§2, §5.1.5) |
| Upgrading PostGIS or PROJ without checking transformations | Coordinates change silently | Control-point tests before and after; custodian sign-off (§5.1.11) |

---

## 11. References

### 11.1 Kit documents

- `ICTA-Systems-Applications-Playbook.md`: master playbook (§4 Standard, §5 Annex 9, §6 D-12 header, "Shared geospatial set").
- `PLAYBOOK-GEO-S-Geospatial-Standards.md`: the requirement IDs `GEO-…`, the pre-release checklist (§5), the category mapping (§6).
- Category playbooks: `PLAYBOOK-1-Mobile-App.md`, `PLAYBOOK-2-Web-Frontend.md`, `PLAYBOOK-3-Web-Backend.md`, `PLAYBOOK-4-Full-Stack.md`, `PLAYBOOK-5-Desktop-App.md`, `PLAYBOOK-6-ERP.md`, `PLAYBOOK-7-Data-Analytics.md`.
- Development playbooks referred to: `PLAYBOOK-1D-Mobile-Development.md`, `PLAYBOOK-2D-Web-Frontend-Development.md`, `PLAYBOOK-3D-Web-Backend-Development.md`, `PLAYBOOK-4D-Full-Stack-Development.md`, `PLAYBOOK-5D-Desktop-Development.md`, `PLAYBOOK-6D-ERP-Development.md`, `PLAYBOOK-7D-Data-Analytics-Development.md`.
- `HANDOVER.md`: work queue and citation format (§6.2).
- `Geospatial-Standards/SOURCES.md`: what each geospatial file is, and what could not be obtained.
- `Certifications/Geospatial-Certifications.md`: GIS certifications (the category playbooks list GISP; none is framework-specific to PostGIS, GeoServer or MapLibre, so this file adds none).

### 11.2 Local framework files cited

**PostGIS** (`Geospatial-Standards/Development/PostGIS/`)
- `Geospatial-Standards/Development/PostGIS/Manual-3.7/PostGIS 3.7 - Administration (install, upgrade, security).pdf`
- `Geospatial-Standards/Development/PostGIS/Manual-3.7/PostGIS 3.7 - Data Management (geometry, geography, SRIDs, validity, indexes).pdf`
- `Geospatial-Standards/Development/PostGIS/Manual-3.7/PostGIS 3.7 - Spatial Queries.pdf`
- `Geospatial-Standards/Development/PostGIS/Manual-3.7/PostGIS 3.7 - Performance Tips.pdf`
- `Geospatial-Standards/Development/PostGIS/Workshop-Practices/PostGIS workshop - security.pdf`
- `Geospatial-Standards/Development/PostGIS/Workshop-Practices/PostGIS workshop - schemas.pdf`
- `Geospatial-Standards/Development/PostGIS/Workshop-Practices/PostGIS workshop - validity.pdf`
- `Geospatial-Standards/Development/PostGIS/Workshop-Practices/PostGIS workshop - indexing.pdf`
- `Geospatial-Standards/Development/PostGIS/Workshop-Practices/PostGIS workshop - projection.pdf`
- `Geospatial-Standards/Development/PostGIS/Workshop-Practices/PostGIS workshop - backup.pdf`

**GeoServer** (`Geospatial-Standards/Development/GeoServer/`)
- `Geospatial-Standards/Development/GeoServer/GeoServer - Running in production.md`
- `Geospatial-Standards/Development/GeoServer/GeoServer - Security.md`
- `Geospatial-Standards/Development/GeoServer/GeoServer - PostGIS data stores, SQL views and connection pooling.md`
- `Geospatial-Standards/Development/GeoServer/GeoServer - OGC API Features and WFS (incl. axis order).md`

**MapLibre** (`Geospatial-Standards/Development/MapLibre/`)
- `Geospatial-Standards/Development/MapLibre/GL-JS-Web/MapLibre GL JS - docs index (install, CSP, workers).md`
- `Geospatial-Standards/Development/MapLibre/GL-JS-Web/MapLibre GL JS guide - v5-to-v6-migration-guide.md`
- `Geospatial-Standards/Development/MapLibre/GL-JS-Web/MapLibre GL JS guide - large-data.md`
- `Geospatial-Standards/Development/MapLibre/GL-JS-Web/MapLibre GL JS guide - mapbox-migration-guide.md`
- `Geospatial-Standards/Development/MapLibre/GL-JS-Web/MapLibre GL JS guide - custom-crs.md`
- `Geospatial-Standards/Development/MapLibre/Native-Mobile/MapLibre Native Android - guides (getting started, configuration, location, GeoJSON).md`
- `Geospatial-Standards/Development/MapLibre/Native-Mobile/MapLibre Native iOS - guides (getting started, Info.plist keys, location privacy, offline, GeoJSON, tiles).md`
- `Geospatial-Standards/Development/MapLibre/Style-Specification/MapLibre Style Specification (root, sources, layers, expressions).pdf`

### 11.3 Official URLs (versions checked 2026-12-09)

| Framework | URL |
|---|---|
| PostGIS | https://postgis.net/ · https://postgis.net/news/ · https://postgis.net/docs/manual-3.7/release_notes.html · version matrix (not obtained): https://trac.osgeo.org/postgis/wiki/UsersWikiPostgreSQLPostGIS |
| PostgreSQL | https://www.postgresql.org/support/versioning/ |
| GeoServer | https://geoserver.org/download/ · https://geoserver.org/blog/ · https://github.com/geoserver/geoserver/wiki/Release-Schedule · https://docs.geoserver.org/ |
| MapLibre GL JS | https://maplibre.org/maplibre-gl-js/docs/ · https://github.com/maplibre/maplibre-gl-js/releases |
| MapLibre Native | https://maplibre.org/maplibre-native/docs/book/ · https://github.com/maplibre/maplibre-native/releases · https://github.com/maplibre/maplibre-gl-native-distribution/releases · https://maplibre.org/news/2026-11-03-maplibre-newsletter-october-2026/ |
| MapLibre Style Specification | https://maplibre.org/maplibre-style-spec/ |
| OGC TEAM Engine and validator | https://cite.ogc.org/teamengine/ |
