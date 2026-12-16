"""`/checklist <method>` and its buttons, as FR-043 will show them (§15.10.2, §14.3)."""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from tenderscout.checklists import checklist, load_sample, press, unanswered
from tenderscout.checklists.answers import Question
from tenderscout.checklists.definitions import definitions
from tenderscout.checklists.usual import SAMPLE_USUAL
from tenderscout.compliance import comply
from tenderscout.db.models import AuditLog, ComplianceItem
from tests.catalogue.tenders import learned

pytestmark = [pytest.mark.fr("FR-027"), pytest.mark.django_db]

OWNER = "OWNER"
CALLBACK_BYTES = 64  # the most Telegram accepts for a button's data


@pytest.fixture(autouse=True)
def _checklists() -> None:
    load_sample()


def question(method: str, key: str) -> Question:
    return next(q for q in checklist(f"/checklist {method}").questions if q.key == key)


def push(method: str, key: str, label: str) -> str:
    data = next(b.data for b in question(method, key).buttons if label in b.label)
    return press(data, actor=OWNER)


def test_checklist_lists_every_item_with_our_answer_and_buttons() -> None:
    comply("/comply TAX_COMPLIANCE true 30/06/2099", actor=OWNER)
    comply("/comply SINGLE_BUSINESS_PERMIT false", actor=OWNER)
    page = checklist("/checklist rfq")
    assert page.title.startswith("RFQ checklist, version 1")
    assert any("No person has checked" in note for note in page.notes)
    icons = {q.key: q.status.icon for q in page.questions}
    assert icons["TAX_COMPLIANCE"] == "✅"
    assert icons["SINGLE_BUSINESS_PERMIT"] == "❌"
    assert icons["AGPO_CERT"] == "❓"
    assert [b.label for b in question("RFQ", "AGPO_CERT").buttons] == [
        "✅ true",
        "❌ false",
    ]
    text = page.as_text()
    assert "❓ Do we hold a valid AGPO certificate" in text
    assert "true (valid to 30/06/2099)" in text


def test_a_button_saves_the_answer_once_for_every_checklist_with_an_audit_row() -> None:
    reply = push("RFQ", "CERT_OF_INCORPORATION", "true")
    assert "CERT_OF_INCORPORATION: held" in reply
    assert question("OPEN", "CERT_OF_INCORPORATION").status.icon == "✅"
    push("OPEN", "CERT_OF_INCORPORATION", "false")
    assert question("RFQ", "CERT_OF_INCORPORATION").status.icon == "❌"
    rows = AuditLog.objects.filter(entity_id="CERT_OF_INCORPORATION", actor=OWNER)
    assert [r.details["changes"]["held"] for r in rows.order_by("id")] == [
        {"old": None, "new": True},
        {"old": True, "new": False},
    ]


def test_confirming_an_answer_keeps_its_date() -> None:
    comply('/comply TAX_COMPLIANCE true 30/06/2099 "KRA"', actor=OWNER)
    push("RFQ", "TAX_COMPLIANCE", "true")
    row = ComplianceItem.objects.get(pk="TAX_COMPLIANCE")
    assert (f"{row.valid_until}", row.text_value) == ("2099-06-30", "KRA")


def test_true_for_an_item_that_runs_out_asks_for_its_date() -> None:
    reply = push("RFQ", "TAX_COMPLIANCE", "true")
    assert "/comply TAX_COMPLIANCE true dd/mm/yyyy" in reply
    assert "expiry date not recorded" in question("RFQ", "TAX_COMPLIANCE").status.text


def test_an_expired_item_is_not_shown_as_held() -> None:
    comply("/comply TAX_COMPLIANCE true 01/01/2020", actor=OWNER)
    status = question("RFQ", "TAX_COMPLIANCE").status
    assert (status.icon, status.text) == ("❌", "true, but it ran out 01/01/2020")


def test_a_figure_is_typed_and_not_pressed() -> None:
    asked = question("OPEN", "AUDITED_ACCOUNTS_YEARS")
    assert asked.buttons == ()
    assert asked.how == "/comply AUDITED_ACCOUNTS_YEARS <figure>"
    comply("/comply AUDITED_ACCOUNTS_YEARS 2", actor=OWNER)
    status = question("OPEN", "AUDITED_ACCOUNTS_YEARS").status
    assert (status.icon, status.text) == ("❌", "2 (3 needed)")
    comply("/comply TURNOVER_AVG_3Y 45000000", actor=OWNER)
    status = question("OPEN", "TURNOVER_AVG_3Y").status
    assert status.text == "45,000,000: compare it with what the tender asks for"


def test_papers_made_for_each_bid_say_so() -> None:
    push("RFQ", "FORM_OF_TENDER_SIGNED", "true")
    status = question("RFQ", "FORM_OF_TENDER_SIGNED").status
    assert status.text == "true (made again for every bid: check it for this one)"


def test_every_button_fits_in_a_telegram_callback() -> None:
    for method in ("OPEN", "EOI", "RFP", "RFQ", "FRAMEWORK"):
        for asked in checklist(f"/checklist {method}").questions:
            for button in asked.buttons:
                assert len(button.data.encode()) <= CALLBACK_BYTES


@pytest.mark.parametrize("data", ["", "x", "c9:CR12", "c1:NOT_IN_THE_REGISTER", "c1:"])
def test_a_button_that_is_not_ours_changes_nothing(data: str) -> None:
    before = AuditLog.objects.count()
    assert "Nothing was changed" in press(data, actor=OWNER)
    assert AuditLog.objects.count() == before


def test_a_true_button_on_a_figure_changes_nothing() -> None:
    assert "needs a figure" in press("c1:TURNOVER_AVG_3Y", actor=OWNER)
    assert ComplianceItem.objects.get(pk="TURNOVER_AVG_3Y").held is None


def test_checklist_without_a_known_method_says_which_there_are() -> None:
    for text in ("/checklist", "/checklist NOPE", "/checklist DIRECT"):
        page = checklist(text)
        assert page.questions == []
        assert "/checklist OPEN" in page.as_text()
    with pytest.raises(ValueError, match="not a /checklist command"):
        checklist("/comply")


@pytest.mark.parametrize("typed", ["two-stage", "TWO STAGE", "two_stage"])
def test_two_stage_uses_the_open_checklist_until_there_are_enough(typed: str) -> None:
    page = checklist(f"/checklist@TenderScoutBot {typed}")
    assert page.title.startswith("OPEN checklist")
    assert "Too few TWO_STAGE tenders" in " ".join(page.notes)


def test_unanswered_items_come_most_frequent_first() -> None:
    items = unanswered()
    assert items[0].count >= items[-1].count
    assert "TAX_COMPLIANCE" in [i.key for i in items]
    assert len({i.key for i in items}) == len(items)
    comply("/comply TAX_COMPLIANCE false", actor=OWNER)
    comply("/comply AUDITED_ACCOUNTS_YEARS 3", actor=OWNER)
    left = {i.key for i in unanswered()}
    assert not left & {"TAX_COMPLIANCE", "AUDITED_ACCOUNTS_YEARS"}


def test_the_usual_values_of_the_sample_are_in_its_own_words() -> None:
    items = {item.key: item for item in definitions().items}
    assert SAMPLE_USUAL
    for key, usual in SAMPLE_USUAL.items():
        assert items[key].catalogue  # otherwise no tender could be compared with it
        for value in usual.values():
            assert str(value) in (items[key].threshold or "")


def test_the_command_prints_the_answers_and_one_tender() -> None:
    out = StringIO()
    call_command("method_checklists", "answers", "RFQ", stdout=out)
    assert "❓ Do we hold a valid AGPO certificate" in out.getvalue()
    tender = learned("Valid ISO 27001 certificate", method_code="RFQ")
    call_command("method_checklists", "tender", str(tender.pk), stdout=out)
    assert "🆕 New: " in out.getvalue()
    with pytest.raises(CommandError, match="no tender"):
        call_command("method_checklists", "tender", str(tender.pk + 1), stdout=out)


def test_an_item_still_counts_on_its_last_day() -> None:
    today = timezone.localdate()
    comply(f"/comply TAX_COMPLIANCE true {today:%d/%m/%Y}", actor=OWNER)
    assert question("RFQ", "TAX_COMPLIANCE").status.icon == "✅"
