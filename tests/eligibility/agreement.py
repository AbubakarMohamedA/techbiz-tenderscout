"""Measuring the verdicts against the Bid Manager's (go-live check A6, blueprint §19.2).

The Bid Manager's review is `tests/golden/verdicts.json`: `reviewed_by` is BID_MANAGER, and
`tenders` lists at least 20 live tenders with `reference`, `bot` (the verdict the bot gave) and
`bid_manager` (the verdict the Bid Manager gives). It does not exist yet.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple

from tenderscout.db.choices import VERDICTS

BY_THE_BID_MANAGER = Path(__file__).resolve().parents[1] / "golden" / "verdicts.json"
AGREEMENT = 0.85
TENDERS = 20


class Reviewed(NamedTuple):
    reference: str
    bot: str
    bid_manager: str


def load_review(path: Path = BY_THE_BID_MANAGER) -> list[Reviewed]:
    """Raises ValueError when the file cannot prove A6."""
    if not path.is_file():
        raise ValueError(f"A6 needs the Bid Manager's verdict on 20 tenders: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["reviewed_by"] != "BID_MANAGER":
        raise ValueError("A6 needs verdicts given by the Bid Manager")
    rows = [Reviewed(**row) for row in data["tenders"]]
    if len({row.reference for row in rows}) < TENDERS:
        raise ValueError(f"A6 needs {TENDERS} different tenders")
    if not {v for row in rows for v in (row.bot, row.bid_manager)} <= set(VERDICTS):
        raise ValueError("A verdict in the review is not one of the four")
    return rows


def agreement(rows: list[Reviewed]) -> float:
    return sum(row.bot == row.bid_manager for row in rows) / len(rows)
