"""The Compliance Register: whether we hold an item, until when, and a few figures (§12.3, FR-026,
ADR 0020). It never holds a document, a name or a contact.

`comply` carries out a `/comply` message and returns the reply; the Telegram bot (FR-043) passes it
the text. `check_register` is the nightly check. `check_pursued_tenders` is for whoever records a
PURSUE decision or a new closing date.
"""

from __future__ import annotations

from tenderscout.compliance.alerts import check_pursued_tenders, check_register
from tenderscout.compliance.command import NotClear
from tenderscout.compliance.register import comply, list_items
from tenderscout.compliance.seed import import_seed

__all__ = [
    "NotClear",
    "check_pursued_tenders",
    "check_register",
    "comply",
    "import_seed",
    "list_items",
]
