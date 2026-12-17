"""Whether we can bid, and how we would be marked (§11.1, §11.2, §11.4, §11.9; FR-029, FR-030,
ADR 0027, ADR 0028).

`assess(tender_id)` holds each requirement of a tender against the Compliance Register, the staff
profiles and the portfolio, and stores the verdict. `notice_for(verdict)` says how the alert is
marked and whether a draft goes with it. `estimate(tender_id)` gives the Estimated Score out of 100,
and `best_chances()` ranks the open tenders by it. Rules only, no Claude.
"""

from __future__ import annotations

from tenderscout.eligibility.estimate import Estimate, estimate, set_assumed_share
from tenderscout.eligibility.notice import Notice, notice_for
from tenderscout.eligibility.ranking import best_chances
from tenderscout.eligibility.store import assess
from tenderscout.eligibility.verdict import Verdict

__all__ = [
    "Estimate",
    "Notice",
    "Verdict",
    "assess",
    "best_chances",
    "estimate",
    "notice_for",
    "set_assumed_share",
]
