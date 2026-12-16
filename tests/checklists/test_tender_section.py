"""The rest of a tender's Checklist section: our answers, which checklist it uses, what is stored
(§15.10.3). The tenders and answers are made up."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from django.utils import timezone

from tenderscout.checklists import compare, load_sample
from tenderscout.compliance import comply
from tenderscout.db.models import (
    Citation,
    Requirement,
    TenderChecklistDiff,
)
from tests.catalogue.tenders import learned
from tests.checklists.comparing import (
    ISO,
    OWNER,
    TAX,
    answer_line,
    cr12,
    the,
)

pytestmark = [pytest.mark.fr("FR-027"), pytest.mark.django_db]


@pytest.fixture(autouse=True)
def _checklists() -> None:
    load_sample()


# Our answers -----------------------------------------------------------------------------------


def test_the_standard_checklist_shows_our_answers() -> None:
    comply("/comply TAX_COMPLIANCE true 30/06/2099", actor=OWNER)
    comply("/comply POWER_OF_ATTORNEY false", actor=OWNER)
    view = compare(learned(TAX).pk)
    assert view.title.startswith("Method: Open tender")
    assert "OPEN checklist, version 1: 11 tenders" in view.title
    assert any("No person has checked" in note for note in view.notes)
    assert answer_line(view, "TAX_COMPLIANCE") == "true (valid to 30/06/2099)"
    assert answer_line(view, "POWER_OF_ATTORNEY") == "false"
    assert answer_line(view, "CERT_OF_INCORPORATION") == "unknown: please answer"
    text = view.as_text()
    assert "✅ Valid Tax Compliance Certificate issued by KRA" in text


def test_an_answer_that_runs_out_before_the_closing_date_is_not_held() -> None:
    closing = timezone.now() + timedelta(days=30)
    before = timezone.localdate() + timedelta(days=10)
    comply(f"/comply TAX_COMPLIANCE true {before:%d/%m/%Y}", actor=OWNER)
    tender = learned(TAX, closing_at=closing)
    row = next(r for r in compare(tender.pk).rows if r.entry.key == "TAX_COMPLIANCE")
    assert row.status.icon == "❌"
    assert f"runs out {before:%d/%m/%Y}" in row.status.text


def test_the_age_of_our_cr12_is_held_against_what_this_tender_asks() -> None:
    issued = timezone.localdate() - timedelta(days=125)  # about four months
    comply(f"/comply CR12 true {issued:%d/%m/%Y}", actor=OWNER)
    icons = {}
    for months in (3, 6):
        tender = learned(cr12(months), closing_at=timezone.now())
        rows = compare(tender.pk).rows
        icons[months] = next(r.status.icon for r in rows if r.entry.key == "CR12")
    assert icons == {3: "❌", 6: "✅"}


def test_a_figure_is_held_against_what_this_tender_asks() -> None:
    def turnover(amount: int) -> dict[str, Any]:
        return {
            "text": f"Average annual turnover of KES {amount:,}",
            "requirement_type": "FINANCIAL_CAPACITY",
            "normalised": {"min_avg_turnover_kes": amount},
        }

    comply("/comply TURNOVER_AVG_3Y 45000000", actor=OWNER)
    texts = [
        answer_line(compare(learned(turnover(amount)).pk), "TURNOVER_AVG_3Y")
        for amount in (40_000_000, 100_000_000)
    ]
    assert texts == [
        "45,000,000 (40,000,000 needed)",
        "45,000,000 (100,000,000 needed)",
    ]
    rows = compare(learned(turnover(100_000_000)).pk).rows
    assert {r.status.icon for r in rows if r.entry.key == "TURNOVER_AVG_3Y"} == {"❌"}


# Which checklist -------------------------------------------------------------------------------


def test_restricted_tenders_use_the_open_checklist() -> None:
    view = compare(learned(TAX, method_code="RESTRICTED").pk)
    assert "OPEN checklist" in view.title
    assert "Too few RESTRICTED tenders" in " ".join(view.notes)


@pytest.mark.parametrize("method", ["DIRECT", None])
def test_a_method_without_a_checklist_shows_everything_asked_as_new(
    method: str | None,
) -> None:
    tender = learned(TAX, method_code=method)
    view = compare(tender.pk)
    assert view.rows == []
    assert "no standard checklist" in view.title.lower()
    the(view, "NEW", "TAX_COMPLIANCE")
    assert TenderChecklistDiff.objects.get().checklist_version is None


# Storing ---------------------------------------------------------------------------------------


def test_comparing_again_replaces_the_differences_of_that_tender_only() -> None:
    other = learned(ISO, method_code="RFQ")
    compare(other.pk)
    tender = learned(ISO, method_code="RFQ")
    compare(tender.pk)
    draft = Citation.objects.create(tender=tender, anchor="FR1", draft_version=1)
    before = TenderChecklistDiff.objects.count()
    compare(tender.pk)
    assert TenderChecklistDiff.objects.count() == before
    assert Citation.objects.exclude(pk=draft.pk).count() == 2
    assert Citation.objects.filter(pk=draft.pk).exists()

    tender.requirement_set.all().delete()
    Requirement.objects.create(tender=tender, stage="MANDATORY", text=TAX)
    compare(tender.pk)
    kinds = TenderChecklistDiff.objects.filter(item_key="ISO_27001")
    assert [d.tender_id for d in kinds] == [other.pk]
    assert not Citation.objects.filter(tender=tender).exclude(pk=draft.pk).exists()


def test_the_text_has_every_part_with_its_citations() -> None:
    closing = datetime(2099, 1, 5, 8, tzinfo=UTC)
    text = compare(learned(TAX, ISO, cr12(3), closing_at=closing).pk).as_text()
    assert "🆕 New: " in text
    assert "[«Tender document», p. 2, MR7]" in text
    assert "➖ Not required: " in text
    assert "🔁 Changed: " in text
    assert "Do we hold a valid ISO/IEC 27001 certificate? (/comply ISO_27001" in text
