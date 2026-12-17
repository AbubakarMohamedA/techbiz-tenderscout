"""Whether we can bid: each requirement of a tender against the Compliance Register, the staff
profiles and the portfolio, and the verdict (§11.1, §11.2, §11.4, FR-029, ADR 0027).

`assess(tender_id)` matches, decides and stores. `notice_for(verdict)` says how the alert is marked
and whether a draft goes with it. Rules only, no Claude.
"""

from __future__ import annotations

from tenderscout.eligibility.notice import Notice, notice_for
from tenderscout.eligibility.store import assess
from tenderscout.eligibility.verdict import Verdict

__all__ = ["Notice", "Verdict", "assess", "notice_for"]
