"""Submission method and the "How to submit" box (blueprint §8.3.4, §13.7; FR-022, ADR 0026).

`record_submission(tender_id)` reads the portal fields, e-GP's pack and the processed documents, and
stores how the bid must be submitted: e-GP, physical, email or mixed, with every detail cited.
`how_to_submit_box(tender_id)` gives the lines of the box below the verdict of the tender email,
with a warning when the entity usually submits another way. `read_submission()` does the reading
without the database.
"""

from __future__ import annotations

from tenderscout.submission.box import (
    BoxLine,
    channel_warning,
    how_to_submit,
    label_text,
)
from tenderscout.submission.read import egp_form, read_submission
from tenderscout.submission.store import (
    how_to_submit_box,
    record_submission,
    usual_channel,
)
from tenderscout.submission.types import (
    CONFIRM_ON_EGP,
    Channel,
    Cited,
    EgpForm,
    Part,
    PortalInfo,
    Submission,
    Usual,
)

__all__ = [
    "CONFIRM_ON_EGP",
    "BoxLine",
    "Channel",
    "Cited",
    "EgpForm",
    "Part",
    "PortalInfo",
    "Submission",
    "Usual",
    "channel_warning",
    "egp_form",
    "how_to_submit",
    "how_to_submit_box",
    "label_text",
    "read_submission",
    "record_submission",
    "usual_channel",
]
