"""The commands about tenders, and the decisions, typed or pressed (§14.3)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from common.storage import ObjectStore
from tenderscout.db.models import (
    Award,
    ComplianceItem,
    EligibilityAssessment,
    Tender,
    TenderBundle,
    TenderDecision,
)
from tenderscout.packs import build_bundle
from tenderscout.portals.by_hand import normalise_ref
from tests.notify.tenders import CLOSES, REF, TITLE, Finished
from tests.telegram.fake_api import Ask, FakeApi, datas, software

pytestmark = [
    pytest.mark.fr("FR-043"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("telegram_on", "redis_client"),
]


def test_open_lists_software_tenders_by_closing_date(ask: Ask) -> None:
    now = timezone.now()
    later = software(title="Later", closing_at=now + timedelta(days=9))
    soon = software(title="Sooner")
    none = software(title="Undated", closing_at=None)
    software(title="Past", closing_at=now - timedelta(days=1))
    software(title="Not ours", is_software=False)
    software(title="Gone", status="CANCELLED")
    EligibilityAssessment.objects.create(tender=soon, verdict="NOT_ELIGIBLE")
    EligibilityAssessment.objects.create(tender=soon, verdict="ELIGIBLE")
    TenderDecision.objects.create(tender=soon, decision="WATCH", decided_by="AUTO")
    [answer] = ask("/open")
    places = [answer.index(f"/tender {t.pk}") for t in (soon, later, none)]
    assert places == sorted(places)
    assert "3 open" in answer
    assert "ELIGIBLE" in answer
    assert "NOT ELIGIBLE" not in answer
    assert "Watch (auto)" in answer
    for hidden in ("Past", "Not ours", "Gone"):
        assert hidden not in answer


def test_today_lists_what_was_found_today(ask: Ask) -> None:
    software(title="New one")
    software(title="Old one", first_seen_at=timezone.now() - timedelta(days=2))
    [answer] = ask("/today")
    assert "New one" in answer
    assert "Old one" not in answer


def test_a_long_list_is_split_between_messages(ask: Ask) -> None:
    for number in range(60):
        software(title=f"Tender {number} " + "word " * 14)
    answers = ask("/open")
    assert len(answers) > 1
    assert all(len(text.encode("utf-16-le")) // 2 <= 4096 for text in answers)
    assert all(f"Tender {n} " in "\n".join(answers) for n in range(60))


def test_tender_by_id_or_reference(ask: Ask, api: FakeApi, store: ObjectStore) -> None:
    tender = Finished(store)
    tender.estimate()
    # As the adapters and the manual intake record it.
    Tender.objects.filter(pk=tender.id).update(tender_ref_normalised=normalise_ref(REF))
    by_id = ask(f"/tender {tender.id}")
    assert REF in by_id[0]
    assert TITLE in by_id[0]
    assert CLOSES in by_id[0]
    assert "Mandatory" in "\n".join(by_id)
    assert "Method:" in by_id[-1]  # its checklist
    assert f"pursue:{tender.id}" in datas(api.buttons[0])
    assert ask(f"/tender {REF.lower()}")[0] == by_id[0]
    assert "no tender" in ask("/tender 999999999999999999999")[0]
    assert "/tender <" in ask("/tender")[0]


def test_two_tenders_with_one_reference(ask: Ask) -> None:
    first, second = (software(tender_ref_normalised="A1") for _ in range(2))
    [answer] = ask("/tender A/1")
    assert f"/tender {first.pk}" in answer
    assert f"/tender {second.pk}" in answer


def test_gaps(ask: Ask, store: ObjectStore) -> None:
    tender = Finished(
        store, {"text": "Valid ISO 9001 certificate"}, {"text": "Valid tax compliance"}
    )
    [before] = ask(f"/gaps {tender.id}")
    assert "not been assessed" in before
    tender.estimate()
    [answer] = ask(f"/gaps {tender.id}")
    assert "ISO 9001" in answer
    assert "p. 1" in answer


def test_top_ranks_by_score_with_buttons(
    ask: Ask, api: FakeApi, store: ObjectStore
) -> None:
    assert "No open tender" in ask("/top")[0]
    tender = Finished(store)
    tender.scores(tender.criterion("Methodology", 10))
    tender.estimate()
    [answer] = ask("/top")
    assert "70/100" in answer
    assert datas(api.buttons[-1]) == [f"pursue:{tender.id}", f"skip:{tender.id}"]


def test_pack_sends_what_there_is(ask: Ask, api: FakeApi, store: ObjectStore) -> None:
    tender = Finished(store)
    assert "no pack" in ask(f"/pack {tender.id}")[0]
    build_bundle(tender.id, store)
    [answer] = ask(f"/pack {tender.id}")
    assert "No draft" in answer
    assert [name.split("_")[0] for name, _ in api.files] == ["requirements"]
    TenderBundle.objects.update(draft_key="drafts/x.docx")
    store.put("drafts/x.docx", b"the draft", "application/octet-stream")
    ask(f"press:pack:{tender.id}")
    assert ("the draft" in str(api.files[1][1])) and api.files[1][0].endswith("v1.docx")


def test_stats(ask: Ask) -> None:
    tender = software(title="Payroll system")
    for amount in (1_000_000, 2_000_000, 6_000_000):
        Award.objects.create(
            tender=tender,
            supplier_name="Example Ltd",
            amount=Decimal(amount),
            award_date=date(2026, 5, 1),
        )
    [answer] = ask("/stats payroll")
    assert "3 awards" in answer
    assert "KES 2,000,000" in answer  # the middle one
    assert "Example Ltd" in answer
    assert "No award" in ask("/stats cement")[0]


# --- decisions ----------------------------------------------------------------------------------
def test_decisions_by_command_and_by_button(ask: Ask, api: FakeApi) -> None:
    tender = software()
    ask(
        f"/pursue {tender.pk} strong fit",
        f"/skip {tender.pk} too small",
        f"press:watch:{tender.pk}",
        f"press:watch:{tender.pk}",  # tapped twice
    )
    rows = TenderDecision.objects.order_by("id")
    assert list(rows.values_list("decision", "reason", "decided_by")) == [
        ("PURSUE", "strong fit", "OWNER"),
        ("SKIP", "too small", "OWNER"),
        ("WATCH", None, "OWNER"),
    ]
    assert api.answered == ["press-1"] * 2


def test_a_decision_is_audited_without_its_words(ask: Ask) -> None:
    from tenderscout.audit.log import tender_history

    tender = software()
    ask(f"/skip {tender.pk} words of a person")
    [entry] = tender_history(tender.pk)
    assert (entry.actor, entry.action) == ("OWNER", "DECISION")
    assert entry.details["decision"] == "SKIP"
    assert "words" not in str(entry.details)


def test_skip_needs_a_reason_when_typed(ask: Ask) -> None:
    tender = software()
    assert "reason" in ask(f"/skip {tender.pk}")[0]
    assert "no tender" in ask("/pursue 0")[0]
    assert "out of date" in ask("press:pursue:0")[0]
    assert "out of date" in ask("press:odd")[0]
    assert not TenderDecision.objects.exists()
    ask(f"press:skip:{tender.pk}")
    assert TenderDecision.objects.get().decision == "SKIP"


def test_pursue_warns_of_items_that_run_out_first(ask: Ask) -> None:
    tender = software()
    ComplianceItem.objects.create(
        key="TAX_COMPLIANCE", held=True, valid_until=timezone.localdate()
    )
    answers = ask(f"/pursue {tender.pk}")
    assert any("TAX_COMPLIANCE runs out" in text for text in answers)
