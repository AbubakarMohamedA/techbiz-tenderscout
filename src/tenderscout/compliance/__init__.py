"""The Compliance Register: whether we hold an item, until when, and a few figures (§12.3, FR-026,
ADR 0020), and the role profiles of key staff (FR-028, ADR 0021). It never holds a document, a name
or a contact.

`comply` carries out a `/comply` message and returns the reply; the Telegram bot (FR-043) passes it
the text. `check_register` is the nightly check. `check_pursued_tenders` is for whoever records a
PURSUE decision or a new closing date.

`staff` does the same for a `/staff` message. `match_key_staff` says which profiles fit what a
tender asks of its key staff.
"""

from __future__ import annotations

from tenderscout.compliance.alerts import check_pursued_tenders, check_register
from tenderscout.compliance.command import NotClear
from tenderscout.compliance.profiles import staff
from tenderscout.compliance.register import comply, list_items
from tenderscout.compliance.seed import import_seed
from tenderscout.compliance.staff_command import Degree
from tenderscout.compliance.staff_matching import (
    Criterion,
    Fit,
    Gap,
    KeyStaffNeed,
    StaffMatch,
    match_key_staff,
)

__all__ = [
    "Criterion",
    "Degree",
    "Fit",
    "Gap",
    "KeyStaffNeed",
    "NotClear",
    "StaffMatch",
    "check_pursued_tenders",
    "check_register",
    "comply",
    "import_seed",
    "list_items",
    "match_key_staff",
    "staff",
]
