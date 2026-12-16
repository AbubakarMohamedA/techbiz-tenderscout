# PPIP fixtures (FR-009)

Bodies of `GET /api/active-tenders` answers recorded on 15 December 2026 (blueprint §4.1), made by
`tools/ppip_fixtures.py` from the samples' `raw/ppip/` folder. People's details (officers'
accounts, contact details, bidders, team members) were removed with
`tenderscout.portals.ppip.privacy.scrub`; the tool stops if an e-mail address or phone number is left.

| File | Recorded request |
|---|---|
| `active-tenders-page-1.json` | `117-`: `?perpage=50&page=1&sortby=published_at&order=desc` (fetched from inside the page) |
| `active-tenders-page-2.json` | `118-`: the same, `page=2` (of 16) |
| `active-tenders-title-system.json` | `119-`: `?perpage=10&page=1&sortby=&order=asc&title=system` (10 tenders, 24 documents) |

Third-party public data: use it for tests only. The tender documents themselves are not in Git;
tests serve stand-in bytes at the recorded `documents[].url` paths.
