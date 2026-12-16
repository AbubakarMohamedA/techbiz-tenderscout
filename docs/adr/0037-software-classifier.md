# ADR 0037: Software classifier, and how the tracks are connected

- Status: Accepted
- Date: 2026-12-16 (FR-017)

## Context

Blueprint §9.1: keyword rules for recall, then Claude on the notice for precision. Accept at
confidence ≥ 0.6; 0.4–0.6 is listed under "Possible software tenders", and `/promote <id>` runs the
full pipeline for one. §9.4 and A2: recall ≥ 95 % and precision ≥ 80 % on 200 labelled titles.
Software is judged by the work, not by the portal category: a licence supply counts (FR-074 sorts
the kinds later). FR-017 must also connect the portal track with the documents track: software
tenders are recorded, downloaded, and each stored document goes to the processor exactly once, also
for manual intake. Some points are open:

- Appendix C's include list misses 3 of the 14 visible golden titles (an email solution, bulk SMS,
  a secret management solution), and a test pins `include` to Appendix C.
- "Confidence" is not defined when Claude says "not software".
- Where the decision is kept, without a schema change.
- Claude answers through the queue in another worker (§5.4.1), which can be off, rate-limited or
  over budget, while the nightly run holds the portal's lock.
- e-GP's list shows a title only; the notice holds the description.
- A file can reach the processor twice: from the portal run and from the pack reader, or after a crash.

## Decision

1. **Two stages.** Stage 1 is the category gate's word search (`Rules.by_words`: excluded phrases are
   masked, then the include words are searched), on title, description and, for e-GP, the notice.
   No word: NOT_SOFTWARE by the rules, without Claude. A software word: Claude's task `CLASSIFY`
   (Haiku, queue priority NIGHTLY), with title, entity, category, description and the first two pages
   of the notice. Supplier-registration calls always go to Claude, as their categories are in the
   documents (subtype `REGISTRATION_CALL`).
2. **Words of our own** go in `include_more` in `config/keywords.yaml`; `include` stays Appendix C.
   Both lists are used by the gate and the classifier, and must be distinct from `exclude`.
3. **Confidence** is defined in the prompt as the likelihood that the tender is software. Accept when
   ≥ `accept_confidence` (0.6) and Claude says software; NOT_SOFTWARE when ≥ 0.6 and it says not;
   POSSIBLE when 0.4 to < 0.6 whichever it says; NOT_SOFTWARE below 0.4.
4. **State in `tender`**: SOFTWARE `is_software = true`; POSSIBLE `is_software = null` with
   `software_confidence`; NOT_SOFTWARE `false`; not decided yet `null`/`null`. Every decision is an
   audit row (`DECISION`, entity `tender_classification`) with outcome, by whom (RULES, CLAUDE,
   PERSON), reason and the id of the text judged. SOFTWARE is final, so its changes keep being
   followed. Anything else is judged again when the tender's text changes, or, when the rules
   decided, when the keywords change. An unchanged tender is never asked about twice.
5. **e-GP**: for a title with a software word, or an unclear one, the notice is read before Claude
   is asked. If it does not open, a likely title is asked about on the title alone, and an unclear
   one stays undecided until the next night.
6. **Waiting.** The run asks while it reads the list. After the list it waits at most
   `classifier.wait_minutes` (30) per portal, polling every 15 s and keeping its lock, and not at all
   while Claude is off, rate-limited or over budget. The LLM worker stores answers as soon as it has
   them. Tenders answered late, or promoted, are fetched by the next night: PPIP reads its list on
   until each such open tender has been listed.
7. **People decide too.** `/promote <id>` (and `manage.py possible_tenders promote <id>`) marks the
   tender SOFTWARE by the owner and sends `crawl.fetch_tender`, which finds that one tender in its
   portal's list (run mode `ONE_TENDER`) and fetches it like a night would. Files given by hand
   (`portals.egp.manual.take_in`) mark the tender SOFTWARE by whoever supplied them.
8. **Exactly once to the processor.** `documents.handover.send_documents` writes an audit row
   (`EXTRACTION`, entity `document`, outcome `SENT`) and publishes the job in the same transaction, for
   each stored document of the tender not yet sent. The ledger's pipeline calls it after a download,
   manual intake after storing, and the main run once at its end for anything left over. Files read
   from a pack are not sent again if the portal already sent them.
9. `portals/ledger.py` was split: the snapshot and its fingerprint are in `portals/snapshot.py`.

## Consequences

- No migration and no new dependency. A2 cannot be passed yet: it needs 200 titles labelled by a
  person (`tests/golden/classifier_titles.json`) and a live run (`make live`). The recorded set in
  `tests/fixtures/classifier/titles.json` was labelled from the titles by the build session, so it
  only shows what the rules and thresholds lose.
- The first night that records e-GP may read about 290 more notices than before.
- A tender in Works is dropped by the gate before the classifier sees it (§9.0), even if it is
  software: PPIP 317110 (a digital patient queue system) is such a case.
- The golden harness's `is_software` label is "software development", narrower than this
  classifier's definition. It was left as it is.
- A night can end with tenders undecided; they are listed by the next night, not lost.
