"""How a tender marks its bids (§7.1, §11.9, FR-073, ADR 0017): scoring tables per lot and component,
their scales, and every minimum.

A reader calls `save_tables` with the tables it saw; e-GP's Mark & Score workbook is read here
(`save_workbook`). The pass mark, the weights and the role of the score follow the chosen facts
(`tenderscout.facts`), so an addendum or a person's decision reaches the tables too. `check_bid`
compares a bid's marks with every minimum.
"""

from __future__ import annotations

from tenderscout.facts.scores import Basis
from tenderscout.scoring.check import (
    Result,
    Shortfall,
    Threshold,
    check_bid,
    pass_mark_text,
    threshold,
)
from tenderscout.scoring.store import save_tables
from tenderscout.scoring.tables import Criterion, PassMark, ScoringTable
from tenderscout.scoring.workbook import read_tables, save_workbook

__all__ = [
    "Basis",
    "Criterion",
    "PassMark",
    "Result",
    "ScoringTable",
    "Shortfall",
    "Threshold",
    "check_bid",
    "pass_mark_text",
    "read_tables",
    "save_tables",
    "save_workbook",
    "threshold",
]
