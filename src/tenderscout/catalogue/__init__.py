"""The Compliance Catalogue: what software tenders ask of the firm and its key staff (§15.5, FR-024,
ADR 0018).

Version 1 is the sample of 21 analysed tenders (`load_sample`). `refresh` counts again with every
tender the bot has learned and makes a new version. `latest` gives the newest version with our
status, which is read from the Compliance Register and the staff profiles each time. Every list
made from it carries its `label` and `notes`: where the counts come from, and who checked them.
"""

from __future__ import annotations

from tenderscout.catalogue.show import Catalogue, Entry, latest
from tenderscout.catalogue.store import load_sample, refresh, set_lead_time

__all__ = ["Catalogue", "Entry", "latest", "load_sample", "refresh", "set_lead_time"]
