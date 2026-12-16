"""Document processor (blueprint §6.3, FR-019, ADR 0014): from a stored file to searchable text.

`process.process_document` does all of it for one `document` row (Celery task `process.document`);
`text.read_document` reads one file; `archive.unpack` unpacks a ZIP safely. A ZIP from a portal
becomes one labelled row per file in `pack_rows.store_pack` (FR-071, ADR 0015), and `templates`
knows the files a person has reviewed. Every file here is
untrusted: its text is data, and nothing in it is run.
"""
