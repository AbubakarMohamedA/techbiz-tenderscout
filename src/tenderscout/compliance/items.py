"""The minimum set of Compliance Register items (§12.3) and how each is answered and dated."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from enum import Enum

from tenderscout.db.models import ComplianceItem

FRESH_MONTHS = 6  # many tenders want a CR12 issued within 6 months
YEAR_DAYS = 365


class Answer(Enum):
    STATUS = "true, false or unknown"
    FIGURE = "a figure"
    EITHER = "true, false, unknown or a figure"


@dataclass(frozen=True)
class Item:
    answer: Answer = Answer.EITHER
    has_limit: bool = False  # true may carry a figure: the limit in KES
    dated_by_issue: bool = False  # its date is the issue date, not a valid-until date
    # Without a date: ask every month, once the answer is this old. None: never ask.
    prompt_after_days: int | None = None

    @property
    def needs_date(self) -> bool:
        return self.prompt_after_days == 0


_STATUS = Item(Answer.STATUS)
_FIGURE = Item(Answer.FIGURE)
_DATED = Item(Answer.STATUS, prompt_after_days=0)

ITEMS: dict[str, Item] = {
    "CERT_OF_INCORPORATION": _STATUS,
    "CR12": Item(Answer.STATUS, dated_by_issue=True, prompt_after_days=0),
    "KRA_PIN": _STATUS,
    "TAX_COMPLIANCE": _DATED,
    "ETIMS_REGISTERED": _STATUS,
    "SINGLE_BUSINESS_PERMIT": _DATED,
    "AGPO_CERT": _DATED,
    "ICTA_ACCREDITATION": _DATED,
    "ISO_9001": _DATED,
    "ISO_27001": _DATED,
    "ODPC_REGISTRATION": _DATED,
    "EGP_SUPPLIER_REG": Item(Answer.STATUS, prompt_after_days=YEAR_DAYS),
    "AUDITED_ACCOUNTS_YEARS": _FIGURE,
    "TURNOVER_AVG_3Y": _FIGURE,
    "YEARS_IN_BUSINESS": _FIGURE,
    "BANK_REFERENCE": _STATUS,
    "COMPANY_PROFILE": _STATUS,
    "POWER_OF_ATTORNEY": _STATUS,
    "BID_SECURITY_FACILITY": Item(Answer.STATUS, has_limit=True, prompt_after_days=0),
}
_OTHER = Item()


def item_of(key: str) -> Item:
    """Items from the catalogue and the checklists are not in the table of §12.3."""
    return ITEMS.get(key, _OTHER)


def runs_out(row: ComplianceItem, fresh_months: int = FRESH_MONTHS) -> date | None:
    """The last day the item can be used, or None when no date is recorded. `fresh_months` is how
    old a tender lets an item be that is dated by its issue."""
    issued_on: date | None = row.issued_on
    valid_until: date | None = row.valid_until
    if not item_of(row.key).dated_by_issue:
        return valid_until
    return _add_months(issued_on, fresh_months) if issued_on else None


def _add_months(day: date, months: int) -> date:
    years, month = divmod(day.month - 1 + months, 12)
    year, month = day.year + years, month + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))
