# ADR 0014: Document processor

- Status: Accepted
- Date: 2026-12-16 (FR-019)

## Context

Blueprint §6.3 gives the steps: type by magic bytes, LibreOffice conversion, text per page with PyMuPDF,
OCR below 50 characters, sections, chunks of about 1,000 tokens with 15% overlap, and safe
unpacking. It does not say what a page is in a workbook, how sections are named, how tokens are
counted, what happens to a ZIP's files, or how LibreOffice and OCR are kept safe. The files are
untrusted (§16).

## Decision

1. **Pages.** `.doc`, `.rtf` and also `.docx` become PDF, so every text has a page to cite; the page
   numbers are those of LibreOffice's layout and can differ from Word's. `.xls` becomes `.xlsx`. In a
   workbook a sheet is a page, its number is the page number and its name is the section.
2. **OCR.** Pages with fewer than 50 characters are copied to a PDF of their own and go through
   `ocrmypdf --skip-text`. That option skips a page with any text, so a scan with a short stamp
   ("Scanned with ...") would stay unread: those pages use `--force-ocr`. `ocr_used` is true
   only when OCR found more text than the page had; a blank page does not count.
3. **Section names.** `doc_chunk.section` holds one fixed title per known section ("Evaluation and
   Qualification Criteria"), whatever the document's wording, so later FRs can look it up. Other
   numbered sections keep their own heading. Text before the first heading has no section. Lists of
   contents, running headers, references in sentences and wrapped capitals (e-GP's PDFs are all in
   capitals) are not headings; the rules are in `headings.py` and `sections.py`.
4. **Tokens** are counted as four characters each. No model is needed on the worker, and bge-m3's
   limit of 8,192 tokens is far away.
5. **ZIP files.** `archive.unpack` writes the files as `0001`, `0002`, ... with mode 0600 and returns
   their original paths. A broken rule refuses the whole archive. Archives inside are not opened. A
   `document` row that is a ZIP is refused by `process_document`: FR-071 makes a row per file.
   Office files are ZIPs too and get the same size limit.
6. **Outside programs** run without a shell, with a clean environment (no credentials), a temporary
   home, file names the bot chose, and a time limit that stops the whole process group. LibreOffice
   gets a profile with macros, active content and linked content off; we checked that it then
   does not fetch a linked picture, and that it does without the profile.
7. **Errors.** A `DocumentError` is the file's fault: it is written to the audit log and not retried.
   Trouble of the machine (storage, a missing program or model) fails the task.
8. **PyMuPDF 1.28.2, not 2.x.** Version 2 requires `pymupdf-layout`, which states no licence on PyPI,
   and `onnxruntime`. We use neither. PyMuPDF itself is AGPL or commercial.

## Consequences

- The processing worker needs LibreOffice, Tesseract and Ghostscript in `/usr/bin`; CI installs them.
- Not done here: the separate container without secrets and ClamAV (§16) belong to deployment and
  security hardening. PDFs are parsed inside the worker process.
- AGPL matters if the bot is ever offered outside TechBiz Africa: then a licence from Artifex or
  another PDF library is needed.
- Section detection was checked by eye on 13 of the analysed tenders that are not held back, not
  measured. A missed heading puts text under the section before it; nothing is lost, and vector
  search still finds it.
