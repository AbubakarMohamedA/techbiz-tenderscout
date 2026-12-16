# ADR 0022: Checklist answers and per-tender differences

- Status: Accepted
- Date: 2026-12-16 (FR-027)

## Context

Blueprint §15.10.2 makes every checklist item a true/false question that is answered once, and §15.10.3
shows each tender as the standard checklist plus what is New, Not required or Changed, with citations.
The extractor (FR-020), the Telegram bot (FR-043) and the e-mail (FR-032) are not built. The blueprint
does not say when a threshold is "usual", what to do with items that the bot cannot look for, or which
methods without a checklist are compared with what.

## Decision

1. **Answers live in the Compliance Register.** `checklist(text)` is `/checklist <method>` and returns
   the items with their status and buttons; `press(data, actor=...)` carries out a button. FR-043
   checks the sender, lays the items out over messages and passes the button's data back (at most 64
   bytes). `actor` is a role.
2. **A button never empties a date.** Pressing the answer that is already there only confirms it. A
   change goes through the same code as `/comply`. Figures (accounts, turnover, years) have no buttons:
   the item shows the `/comply` command to type.
3. **One function per tender.** `compare(tender_id)` compares with the newest checklist, replaces the
   rows of `tender_checklist_diff` and returns the section (`as_text()` for plain text). Whoever saves
   requirements or builds a message calls it again; nothing is cached.
4. **Which checklist.** The method's own; TWO_STAGE and RESTRICTED use OPEN until they have 5 tenders,
   and say so. Other methods, and an unknown method, have none: everything asked for is New and
   `checklist_version` is null.
5. **Citations.** `tender_checklist_diff.citation_id` references `citation`, as §15.10.3 says, so each
   cited difference gets a `citation` row with the anchor `checklist:<key>` and no draft version. The
   sheet of a workbook goes into `clause`, as that table has no sheet column. Documents are named by
   title; the `TD-n` labels of §13.5 do not exist yet. A quote that was not found on its page is marked.
6. **Not required** is only said of items that the catalogue's rules can find (51 of the sample's 184).
   The others say "not looked for in this tender". It is not said when the portal itself asks for the
   item: a supplier account on e-GP, or a tender or performance security in the notice. When the
   tender's own words rule an item out ("tender security is not required") they are quoted and cited.
7. **Changed** compares only thresholds with a usual value: the one that more than half of the learned
   tenders stating it have in common. For six items the sample's words give a usual value
   (`SAMPLE_USUAL`); it stays until 5 learned tenders state one. Without a usual value the tender's own
   threshold is shown beside the item and nothing is called changed. Years by name count as a number.
8. **Our status is held against the tender**: on its closing date, with the age it allows for a CR12, and
   with the figure it asks for. This is display only; the verdict is FR-029.
9. **What no rule recognises** is listed with its citation under "Not recognised". It is not made into a
   register key, because a guessed key would be asked again under another name.
10. **Papers made for each bid** (Form of Tender, declarations) keep one answer, as §15.10.2 says, with
    the note that they are made again for every bid.

## Consequences

- **"Not required" can be wrong.** On the 14 analysed tenders that are not held back, 111 items were
  called not required and the analysts had 19 of them in their checklist. Seven were the e-GP supplier
  account, because that measurement had no portal record. The other 12 (third-party insurance 6 times,
  performance security twice, tender security, WIBA, local office, certified staff) were in the contract
  conditions, were missing from the requirements, or were missed by a rule. Every list therefore says
  what "Not required" rests on. These are the fixtures' requirements, not the bot's own extraction.
- 149 of those tenders' 1,491 requirements were not recognised and are listed for a person to read.
- Key staff items have an answer here and role profiles in `staff_profile`; FR-029 uses the profiles.
- An answer by reply to the e-mail (§15.10.3 C) needs incoming e-mail, which no FR has built; the
  questions are numbered and show the `/comply` command.
- `unanswered()` gives the list for the weekly digest (§15.10.2); nothing sends it yet.
- The register is still not encrypted (ADR 0020), and the differences show our status only in messages:
  `tender_checklist_diff` holds none.
