# e-GP fixtures (FR-011)

Bodies of `/api/` answers recorded on 15 December 2026 (blueprint §4.2.2), made by
`tools/egp_fixtures.py` from the samples' `raw/egp/` folder. The fields that can name a person
(contact person, heads of procurement) were removed with `tenderscout.portals.egp.parse.without_people`;
the tool stops if an e-mail address or phone number is left.

| File | Recorded request |
|---|---|
| `active-page-1.json`, `active-page-2.json` | `112-`, `213-`: `POST /api/xcommon/get-ten-tab-tender-details`, `"tab":"1"`, `"page"` 0 and 1 (of 98) |
| `notice-<Tender ID>.json` | `115-`, `215-`, `219-`, `223-`, `227-`: `POST /api/tender/get-tender-details/0/<Tender ID>/1/0` |
| `procurement-types.json` | `111-`: `GET /api/xcommon/get-master-procurementtype`, the category IDs (FR-013) |

Third-party public data: use it for tests only. The document ZIP is not in Git; the tests' site
(`tests/portals/egp_site.py`) gives stand-in bytes. That site copies the markup of the recorded pages
(`list-active.html`, `notice-0.html`) as far as the adapter uses it.
