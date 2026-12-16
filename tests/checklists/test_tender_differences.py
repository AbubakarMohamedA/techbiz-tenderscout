"""One tender against the standard checklist of its method: New, Not required, Changed (§15.10.3).
The tenders and answers are made up."""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.checklists import compare, load_sample, press, rebuild
from tenderscout.db.models import (
    ComplianceItem,
    Requirement,
    SourceCitation,
    TenderChecklistDiff,
    TenderSource,
)
from tests.catalogue.tenders import learned
from tests.checklists.comparing import (
    ISO,
    OWNER,
    TAX,
    cr12,
    found,
    security,
    the,
)
from tests.db.factories import make_tender

pytestmark = [pytest.mark.fr("FR-027"), pytest.mark.django_db]


@pytest.fixture(autouse=True)
def _checklists() -> None:
    load_sample()


# The listed tests ------------------------------------------------------------------------------


def test_an_item_not_in_the_checklist_is_new_with_citation_and_question() -> None:
    tender = learned(TAX, ISO, method_code="RFQ")
    view = compare(tender.pk)

    new = the(view, "NEW", "ISO_27001")
    assert "Valid ISO 27001 certificate" in new.detail
    assert new.source == "«Tender document», p. 2, MR7"
    [question] = [q for q in view.questions if q.key == "ISO_27001"]
    assert question.text == "Do we hold a valid ISO/IEC 27001 certificate?"
    assert [b.label for b in question.buttons] == ["✅ true", "❌ false"]
    assert ComplianceItem.objects.get(pk="ISO_27001").held is None

    row = TenderChecklistDiff.objects.get(tender=tender, item_key="ISO_27001")
    assert (row.diff_type, row.checklist_version) == ("NEW", 1)
    cited = row.citation
    assert cited is not None
    assert (cited.pdf_page, cited.clause) == (2, "MR7")
    assert (cited.snippet, cited.verified) == ("Valid ISO 27001 certificate", True)
    assert found(view, "NEW", "TAX_COMPLIANCE") is None


def test_a_checklist_item_not_asked_for_is_not_required() -> None:
    tender = learned(TAX, method_code="RFQ")
    view = compare(tender.pk)
    not_required = the(view, "NOT_REQUIRED", "SINGLE_BUSINESS_PERMIT")
    assert "Not asked for" in not_required.detail
    assert found(view, "NOT_REQUIRED", "TAX_COMPLIANCE") is None
    row = TenderChecklistDiff.objects.get(
        tender=tender, item_key="SINGLE_BUSINESS_PERMIT"
    )
    assert (row.diff_type, row.citation) == ("NOT_REQUIRED", None)


def test_the_same_item_with_another_threshold_is_changed() -> None:
    tender = learned(TAX, cr12(3))
    view = compare(tender.pk)
    changed = the(view, "CHANGED", "CR12")
    assert "within 3 months (usually within 6 months)" in changed.detail
    assert changed.source == "«Tender document», p. 2"
    row = TenderChecklistDiff.objects.get(tender=tender, item_key="CR12")
    assert row.diff_type == "CHANGED"
    assert row.citation is not None
    assert row.citation.pdf_page == 2

    same = compare(learned(TAX, cr12(6)).pk)
    assert found(same, "CHANGED", "CR12") is None
    assert found(same, "NOT_REQUIRED", "CR12") is None


def test_an_answered_new_item_is_saved_and_shows_answered_on_the_next_tender() -> None:
    first = compare(learned(TAX, ISO, method_code="RFQ").pk)
    [question] = [q for q in first.questions if q.key == "ISO_27001"]
    press(question.buttons[0].data, actor=OWNER)
    assert ComplianceItem.objects.get(pk="ISO_27001").held is True

    view = compare(learned(TAX, ISO, method_code="RFQ").pk)
    new = the(view, "NEW", "ISO_27001")
    assert new.status is not None
    assert new.status.icon == "✅"
    assert not [q for q in view.questions if q.key == "ISO_27001"]


# New -------------------------------------------------------------------------------------------


def test_an_item_the_bot_has_never_seen_gets_a_question_of_its_own() -> None:
    nema = {"text": "Valid NEMA licence", "requirement_type": "NEMA_LICENCE"}
    view = compare(learned(nema).pk)
    the(view, "NEW", "NEMA_LICENCE")
    [question] = [q for q in view.questions if q.key == "NEMA_LICENCE"]
    assert question.text == "Can we meet this: Nema licence?"


def test_what_the_rules_do_not_recognise_is_listed_and_never_lost() -> None:
    odd = {"text": "A letter from the moon", "requirement_type": "OTHER_MANDATORY"}
    bad_type = {"text": "Something else", "requirement_type": "not a key; at all"}
    view = compare(learned(TAX, odd, bad_type).pk)
    assert [u.text for u in view.unrecognised] == [odd["text"], bad_type["text"]]
    assert view.unrecognised[0].source == "«Tender document», p. 2"
    assert "A letter from the moon" in view.as_text()
    assert ComplianceItem.objects.filter(pk__contains=" ").count() == 0


def test_a_quote_not_found_on_its_page_is_marked() -> None:
    tender = learned(TAX, ISO, method_code="RFQ")
    SourceCitation.objects.filter(page=2).update(match="NOT_FOUND")
    new = the(compare(tender.pk), "NEW", "ISO_27001")
    assert "not found on that page: check" in new.source
    cited = TenderChecklistDiff.objects.get(tender=tender, item_key="ISO_27001")
    assert cited.citation is not None
    assert cited.citation.verified is False


def test_a_spreadsheet_is_cited_by_its_sheet() -> None:
    tender = learned(ISO, method_code="RFQ")
    SourceCitation.objects.update(page=None, sheet="Evaluation")
    assert the(compare(tender.pk), "NEW", "ISO_27001").source == (
        "«Tender document», sheet Evaluation, MR7"
    )


def test_a_requirement_without_citation_rows_uses_its_own_source_or_says_so() -> None:
    tender = learned(ISO, method_code="RFQ")
    document = SourceCitation.objects.get().document
    SourceCitation.objects.all().delete()
    assert the(compare(tender.pk), "NEW", "ISO_27001").source == "source not recorded"
    Requirement.objects.update(source_document=document, source_page=9)
    source = the(compare(tender.pk), "NEW", "ISO_27001").source
    assert source.startswith("«Tender document», p. 9, MR7")
    assert "check" in source  # nobody compared its words with the page


# Not required ----------------------------------------------------------------------------------


def test_items_the_rules_cannot_find_are_never_called_not_required() -> None:
    view = compare(learned(TAX).pk)
    assert found(view, "NOT_REQUIRED", "SUBMITTED_BEFORE_DEADLINE") is None
    row = next(r for r in view.rows if r.entry.key == "SUBMITTED_BEFORE_DEADLINE")
    assert row.compared is False
    assert "not looked for in this tender" in view.as_text()


def test_the_supplier_account_is_needed_for_every_egp_tender() -> None:
    tender = learned(TAX)
    the(compare(tender.pk), "NOT_REQUIRED", "EGP_SUPPLIER_REG")
    TenderSource.objects.create(tender=tender, portal="EGP", portal_key="41495")
    assert found(compare(tender.pk), "NOT_REQUIRED", "EGP_SUPPLIER_REG") is None


def test_security_that_the_tender_says_is_not_required() -> None:
    words = "Tender security is not required"
    view = compare(learned(TAX, words).pk)
    difference = the(view, "NOT_REQUIRED", "TENDER_SECURITY")
    assert f'The tender says: "{words}"' in difference.detail
    assert difference.source == "«Tender document», p. 2"
    row = TenderChecklistDiff.objects.get(item_key="TENDER_SECURITY")
    assert row.citation is not None
    assert row.citation.snippet == words


def test_security_that_only_the_portal_states_is_required() -> None:
    view = compare(learned(TAX, tender_security_amount=600_000).pk)
    assert found(view, "NOT_REQUIRED", "TENDER_SECURITY") is None
    row = next(r for r in view.rows if r.entry.key == "TENDER_SECURITY")
    assert row.asks == "KES 600,000 on the portal"

    view = compare(learned(TAX, performance_security_text="Applicable: 10%").pk)
    assert found(view, "NOT_REQUIRED", "PERFORMANCE_SECURITY") is None
    view = compare(learned(TAX, performance_security_text="Not applicable").pk)
    the(view, "NOT_REQUIRED", "PERFORMANCE_SECURITY")


def test_what_not_required_rests_on_is_said() -> None:
    notes = " ".join(compare(learned(TAX).pk).notes)
    assert "none of the 1 requirements read asks for it" in notes
    assert "contract conditions" in notes


@pytest.mark.parametrize(
    ("requirement_type", "key"),
    [
        ("LOCAL_CONTENT_40PCT", "FOREIGN_LOCAL_CONTENT_40PCT"),
        ("NO_PUBLIC_OFFICIALS", "NOT_PUBLIC_OFFICER_RELATIVE"),
        ("JV_LETTER_OF_INTENT", "JV_LETTER_OF_INTENT_SIGNED"),
    ],
)
def test_a_type_that_the_checklist_has_under_another_key_is_not_new(
    requirement_type: str, key: str
) -> None:
    asked = {"text": "As asked", "requirement_type": requirement_type}
    view = compare(learned(TAX, asked).pk)
    assert found(view, "NEW", requirement_type) is None
    assert found(view, "NEW", key) is None
    assert next(r for r in view.rows if r.entry.key == key).compared is True


def test_a_tender_that_was_not_read_is_not_compared() -> None:
    view = compare(make_tender(method_code="OPEN").pk)
    assert view.differences == []
    assert view.rows
    assert "have not been read" in view.as_text()
    assert not TenderChecklistDiff.objects.exists()


# Changed ---------------------------------------------------------------------------------------


def test_the_usual_amount_comes_from_the_learned_tenders() -> None:
    for _ in range(3):
        learned(TAX, security(100_000))
    learned(TAX, security(250_000))
    rebuild()
    changed = the(compare(learned(security(500_000)).pk), "CHANGED", "TENDER_SECURITY")
    assert "KES 500,000 (usually KES 100,000)" in changed.detail
    row = TenderChecklistDiff.objects.get(diff_type="CHANGED")
    assert row.checklist_version == 2


def test_without_a_usual_value_the_tenders_own_is_shown_but_not_called_changed() -> (
    None
):
    for amount in (100_000, 200_000, 300_000):  # no value is the usual one
        learned(TAX, security(amount))
    rebuild()
    view = compare(learned(security(12_000_000)).pk)
    assert found(view, "CHANGED", "TENDER_SECURITY") is None
    row = next(r for r in view.rows if r.entry.key == "TENDER_SECURITY")
    assert row.asks == "KES 12,000,000"


def test_a_few_learned_tenders_do_not_replace_the_usual_value_of_the_sample() -> None:
    learned(TAX, cr12(3))
    rebuild()
    the(compare(learned(cr12(3)).pk), "CHANGED", "CR12")
    for _ in range(4):
        learned(TAX, cr12(3))
    rebuild()  # five learned tenders say 3 months: that is the usual value now
    assert found(compare(learned(cr12(3)).pk), "CHANGED", "CR12") is None


def test_the_years_of_accounts_are_counted() -> None:
    def accounts(*years: int | str) -> dict[str, Any]:
        return {
            "text": "Audited accounts",
            "requirement_type": "AUDITED_ACCOUNTS",
            "normalised": {"years": list(years)},
        }

    usual = compare(learned(accounts(2023, 2024, 2025)).pk)
    assert found(usual, "CHANGED", "AUDITED_ACCOUNTS_YEARS") is None
    financial_years = compare(learned(accounts("2022/2023", "2023/24", "2024/2025")).pk)
    assert found(financial_years, "CHANGED", "AUDITED_ACCOUNTS_YEARS") is None
    two = compare(learned(accounts(2024, 2025)).pk)
    changed = the(two, "CHANGED", "AUDITED_ACCOUNTS_YEARS")
    assert "the last 2 years (usually the last 3 years)" in changed.detail


def test_lots_with_different_thresholds_are_all_shown() -> None:
    tender = learned(cr12(6, lot_no="1"), cr12(3, lot_no="2"))
    changed = the(compare(tender.pk), "CHANGED", "CR12")
    assert "within 3 months or within 6 months" in changed.detail
    assert changed.source == "«Tender document», p. 2, lot 2"  # where it differs
