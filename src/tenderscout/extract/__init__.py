"""Requirement extraction with citations and validation (§10.1-10.5, §13.5, ADR 0023).

    progress = advance(tender_id)   # WAITING, FAILED or DONE; call again until it is not WAITING

`advance` puts the passes on the Claude queue and, once they are answered, checks and saves the
requirements. Call it after the tender's documents were processed (FR-019), and again after the
Claude worker ran. It can be called any number of times: an answered input is not asked again.

The pipeline is loaded on first use, so that `extract.taxonomy` can be imported without Django
(the offline evaluation does).
"""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tenderscout.extract.pipeline import Progress, advance, is_verified

__all__ = ["Progress", "advance", "is_verified"]


def __getattr__(name: str) -> Any:
    if name in __all__:
        return getattr(import_module("tenderscout.extract.pipeline"), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
