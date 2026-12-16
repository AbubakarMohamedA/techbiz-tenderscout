"""Which tenders are for software (§9.1 to §9.4, ADR 0037): keyword rules first, then Claude.

    step = ask(tender_id)      # for a recorded tender: wanted, not wanted, or Claude is asked
    apply_answers()            # what Claude has answered since

The nightly runs use `night.Classifier`. What Claude is unsure about is in `possible_tenders()`
until the owner picks it with `promote("/promote 12")`.
"""

from __future__ import annotations

from tenderscout.classify.decisions import Step, apply_answers, ask
from tenderscout.classify.possible import possible_section, possible_tenders
from tenderscout.classify.promote import promote

__all__ = [
    "Step",
    "apply_answers",
    "ask",
    "possible_section",
    "possible_tenders",
    "promote",
]
