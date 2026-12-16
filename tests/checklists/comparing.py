"""Made-up requirements, and ways to look into a tender's Checklist section (FR-027)."""

from __future__ import annotations

from typing import Any

from tenderscout.checklists.tender import Difference, TenderChecklist

OWNER = "OWNER"
TAX = "Valid tax compliance certificate"
ISO = {
    "text": "Valid ISO 27001 certificate",
    "requirement_type": "CERTIFICATION_ISO",
    "code": "MR7",
}


def cr12(months: int, **values: Any) -> dict[str, Any]:
    return {
        "text": f"CR12 issued within the last {months} months",
        "requirement_type": "CR12_DIRECTORS",
        "normalised": {"issued_within_months": months},
    } | values


def security(amount: int) -> dict[str, Any]:
    return {
        "text": f"Tender security of KES {amount:,}",
        "requirement_type": "TENDER_SECURITY",
        "normalised": {"amount_kes": amount},
    }


def found(view: TenderChecklist, kind: str, key: str) -> Difference | None:
    return next((d for d in view.differences if (d.kind, d.key) == (kind, key)), None)


def the(view: TenderChecklist, kind: str, key: str) -> Difference:
    difference = found(view, kind, key)
    assert difference is not None
    return difference


def answer_line(view: TenderChecklist, key: str) -> str:
    return next(row.status.text for row in view.rows if row.entry.key == key)
