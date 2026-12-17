# ADR 0029: Tender bundle and portal-documents ZIP

- Status: Accepted
- Date: 2026-12-17 (FR-031)

## Context

Blueprint §13.6 gives the folders of the bundle. Some points are open or not in the data:

- A `document` row is one content. It has no column for the file's name, and equal bytes under two
  names are one row. "Original file names" and "every portal document" need both.
- e-GP numbers no files: after a change of the notice the same file has a new id (ADR 0032).
- PPIP has no notice page that the bot opens (ADR 0031), but the bundle has a "notice page saved as PDF".
- Gap types are FR-034's, the draft is FR-054's, and §7 names no key for the requirements file.

## Decision

1. **Where.** `tenderscout.packs.build_bundle(tender_id)` makes everything, stores it and writes the
   `tender_bundle` row. The version is the ledger's `evaluations` (ADR 0036), else 1. A second call for
   the same version replaces the first.
2. **Original names.** The audit row of each download now has the file's `name` as the portal gave it
   (`details.name`), for both portals and for files given by hand. No column was added. Older downloads
   take the name from their address, else from the title. Only unsafe characters are removed: those that
   Windows refuses, slashes, and control and formatting characters. Names are cut at 200 bytes.
3. **Order.** PPIP: the order of its record, then its addenda. e-GP: attachments, then the tender's
   document, as they were downloaded. A tender on both portals: the first portal's files first. The same
   bytes listed twice are there twice. The prefix has two digits, or three above 99 files.
4. **What the portal shows now.** A file that PPIP no longer lists, and an older version of an e-GP file,
   are not in the ZIPs. The README lists them under "No longer on the portal", with their SHA-256. PPIP
   files that are listed but were not downloaded are named under "Listed on the portal, but not in this
   bundle". e-GP gives no list to compare with.
5. **Untouched.** Each file is checked against its recorded SHA-256 and stored in the ZIP without
   compression (§13.4). A lost or damaged file stops the bundle with a `StorageError`.
6. **IDs.** TD-1, TD-2 ... follow that order, so TD-2 is the file `02_...`. Files inside a ZIP get TD-2.1
   in the archive's order. A ZIP that is not safe to open (ADR 0014) is kept, and its line says that its
   contents could not be listed. The saved notice page is not a portal file: its label is "Notice".
   `Bundle.register` gives the labels to whoever writes citations (FR-032, FR-054).
7. **Notice.** e-GP: the newest saved page. PPIP: LibreOffice makes a PDF of the captured data, and it says
   "Made by TenderScout ... This is not a page of the portal". Both get the captured record as JSON,
   without the "added by hand" mark.
8. **Addenda** are in `01_Portal_Documents`, as on the portal, and again in `05_Addenda` in the order
   received, with those found inside e-GP's ZIPs.
9. **Requirements file.** The columns of §13.6, with the lot and the exact words of the source. The status is
   that of the newest assessment. The gap type of an unmet item is "Not classified yet" until FR-034. It is
   stored as `bundles/{tender_id}/v{n}/requirements_{ref}.xlsx`, next to the bundle.
10. **Draft.** When the version's `tender_bundle.draft_key` is set, that file goes into `03_Draft`.

## Consequences

- The pipeline (FR-042) or the email (FR-032) calls `build_bundle` after the verdict. The worker needs
  LibreOffice for PPIP tenders, as it does for documents.
- FR-032 takes `<Ref>_Notice.pdf` out of the bundle: `tender_bundle` has no column for it.
- The README and the requirements file show our verdict and status: for the team only. FR-048 must count
  them as private data.
- Each portal document is in storage three times: by itself and in both ZIPs, as §13.6 asks.
- If an e-GP notice goes back to exactly an earlier text, the file of the version in between still counts
  as the newest, because the earlier one is not downloaded again.
- FR-034 fills the gap type in `packs/requirements.py`.
