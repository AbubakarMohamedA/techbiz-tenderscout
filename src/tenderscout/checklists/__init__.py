"""Method Checklists: one standard checklist per procurement method, Core and Common items with how
often they appear and example citations (§15.10.1, FR-025, ADR 0019).

Version 1 of each method is the sample of 21 analysed tenders (`load_sample`). `rebuild` counts again
with every learned tender, makes new versions and announces items that join or leave. `latest` gives
the newest version of a method. Every list made from it carries its `title` and `notes`: where the
counts come from, and who checked them.

`checklist` and `press` are the `/checklist` command and its true/false buttons (§15.10.2).
`compare` gives one tender's Checklist section: our answers and what is new, not required or
changed in it (§15.10.3, FR-027, ADR 0022).
"""

from __future__ import annotations

from tenderscout.checklists.answers import checklist, press, unanswered
from tenderscout.checklists.show import Checklist, Entry, every_latest, latest
from tenderscout.checklists.store import load_sample, rebuild
from tenderscout.checklists.tender import compare

__all__ = [
    "Checklist",
    "Entry",
    "checklist",
    "compare",
    "every_latest",
    "latest",
    "load_sample",
    "press",
    "rebuild",
    "unanswered",
]
