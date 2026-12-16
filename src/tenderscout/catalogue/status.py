"""Our status for a catalogue item, from the Compliance Register and the staff profiles (§15.5 step 6).

Read each time, never stored in the catalogue. Whether an item meets one tender's threshold is the
eligibility check's question (FR-029), not answered here. Figures (turnover) are not shown.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.utils import timezone

from tenderscout.catalogue.definitions import Rule, definitions
from tenderscout.db.models import CatalogueItem, ComplianceItem, StaffProfile

HELD, EXPIRING, MISSING = "HELD", "EXPIRING", "MISSING"
UNKNOWN, PER_BID = "UNKNOWN", "PER_BID"
EXPIRING_DAYS = 30  # the first expiry alert (§12.3)

type Status = tuple[str, str]  # the code, and the words people see


class Statuses:
    """Loads the register and the active profiles once, for a whole list."""

    def __init__(self) -> None:
        self._register = ComplianceItem.objects.in_bulk()
        self._staff = list(StaffProfile.objects.filter(active=True))
        self._today = timezone.localdate()

    def of(self, item: CatalogueItem) -> Status:
        if item.answered_by == "PER_BID":
            return PER_BID, "Prepared for each bid"
        if item.answered_by == "STAFF":
            return _of_staff(definitions().rules[item.key], self._staff)
        row = self._register.get(item.compliance_key_id or "")
        return _of_register(row, self._today) if row else (UNKNOWN, "Unknown")


def _of_register(row: ComplianceItem, today: date) -> Status:
    held = row.held
    if held is None and row.number_value is not None:
        held = row.number_value > 0
    if held is None:
        return UNKNOWN, "Unknown"
    if not held:
        return MISSING, "Missing"
    if row.valid_until is None:
        issued = f", issued {row.issued_on:%d/%m/%Y}" if row.issued_on else ""
        return HELD, f"Held{issued}"
    until = f"{row.valid_until:%d/%m/%Y}"
    if row.valid_until < today:
        return MISSING, f"Missing: expired {until}"
    if row.valid_until <= today + timedelta(days=EXPIRING_DAYS):
        return EXPIRING, f"Expiring {until}"
    return HELD, f"Held, valid to {until}"


def _of_staff(rule: Rule, staff: list[StaffProfile]) -> Status:
    if rule.role is None or not staff:
        return UNKNOWN, "Unknown"
    suitable = [p for p in staff if rule.role.search(p.role or "") and _has(p, rule)]
    return (HELD, "Held") if suitable else (MISSING, "Missing")


def _has(profile: StaffProfile, rule: Rule) -> bool:
    if not rule.certificates:
        return True
    certificates = profile.certifications or {}
    held = {name.casefold() for name, has in certificates.items() if has}
    return any(name.casefold() in held for name in rule.certificates)
