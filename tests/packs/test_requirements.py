"""requirements_<ref>.xlsx: stage, code, text, citation, our status, gap type (§13.6)."""

from __future__ import annotations

import io
from typing import Any

import openpyxl
import pytest

from common.storage import ObjectStore
from tenderscout.db.models import (
    EligibilityAssessment,
    Requirement,
    RequirementMatch,
    SourceCitation,
    Tender,
)
from tenderscout.packs import Bundle, build_bundle
from tests.packs.tenders import egp_file, egp_tender, full_zip

pytestmark = [pytest.mark.fr("FR-031"), pytest.mark.django_db]


def sheet_rows(store: ObjectStore, bundle: Bundle) -> list[list[Any]]:
    assert bundle.row.requirements_xlsx_key is not None
    data = store.get(bundle.row.requirements_xlsx_key)
    sheet = openpyxl.load_workbook(io.BytesIO(data)).worksheets[0]
    return [list(row) for row in sheet.iter_rows(values_only=True)]


def asks(
    tender: Tender,
    document: Any,
    match: str = "EXACT",
    page: int | None = 23,
    sheet: str | None = None,
    **values: Any,
) -> Requirement:
    columns = {"stage": "MANDATORY", "text": "Valid tax compliance certificate"}
    row = Requirement.objects.create(tender=tender, **(columns | values))
    SourceCitation.objects.create(
        requirement=row,
        document=document,
        page=page,
        sheet=sheet,
        snippet="tax",
        match=match,
    )
    return row


def test_each_requirement_has_citation_status_and_gap_type(store: ObjectStore) -> None:
    tender = egp_tender()
    document = egp_file(store, tender, "document:v1", b"%PDF r", "RFP.pdf")
    technical = asks(tender, document, stage="TECHNICAL", code="TR1", text="=1+1")
    tax = asks(tender, document, code="MR4")
    asks(tender, document, match="NOT_FOUND", text="Not on that page")
    assessment = EligibilityAssessment.objects.create(tender=tender)
    for row, status in ((technical, "MET"), (tax, "NOT_MET")):
        RequirementMatch.objects.create(
            assessment=assessment, requirement=row, status=status
        )
    bundle = build_bundle(tender.pk, store)

    header, *rows = sheet_rows(store, bundle)
    assert header == [
        "Stage", "Lot", "Code", "Requirement", "Citation", "Exact words", "Our status",
        "Gap type",
    ]  # fmt: skip
    where = "TD-1 «RFP.pdf», p. 23"
    unverified = f"{where} [UNVERIFIED SOURCE — CHECK]"
    assert rows == [
        ["Mandatory", "ALL", "MR4", tax.text, f"{where}, MR4", "tax", "Not met",
         "Not classified yet"],
        ["Mandatory", "ALL", None, "Not on that page", unverified, "tax",
         "Not assessed yet", None],
        ["Technical", "ALL", "TR1", "=1+1", f"{where}, TR1", "tax", "Met", None],
    ]  # fmt: skip
    assert bundle.row.requirements_xlsx_key is not None
    inside = full_zip(store, bundle)["04_Requirements/requirements_KEN_1.xlsx"]
    assert inside == store.get(bundle.row.requirements_xlsx_key)


def test_a_citation_says_when_its_source_is_replaced_a_sheet_or_not_known(
    store: ObjectStore,
) -> None:
    tender = egp_tender()
    old = egp_file(store, tender, "document:v1", b"%PDF old", "RFP.pdf")
    new = egp_file(store, tender, "document:v2", b"%PDF new", "RFP.pdf")
    asks(tender, old)
    asks(tender, new, page=None, sheet="TECH")
    Requirement.objects.create(tender=tender, stage="OTHER", text="No source")
    _, *rows = sheet_rows(store, build_bundle(tender.pk, store))
    assert [row[4] for row in rows] == [
        "«RFP.pdf» (no longer on the portal), p. 23",
        "TD-1 «RFP.pdf», sheet TECH",
        "[UNVERIFIED SOURCE — CHECK]",
    ]


def test_without_requirements_the_sheet_says_so(store: ObjectStore) -> None:
    _, *rows = sheet_rows(store, build_bundle(egp_tender().pk, store))
    assert [row[0] for row in rows] == ["No requirements have been read yet."]
