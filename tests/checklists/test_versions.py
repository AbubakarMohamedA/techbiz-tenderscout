"""Version 1 from the 21 analysed tenders, later versions from learned tenders, and what is
announced when an item joins or leaves a checklist (§15.10.1)."""

from __future__ import annotations

import pytest

from tenderscout.audit import SYSTEM
from tenderscout.checklists import latest, load_sample, rebuild
from tenderscout.checklists.definitions import definitions
from tenderscout.db.models import (
    AuditLog,
    ComplianceItem,
    MethodChecklistItem,
    MethodChecklistVersion,
    Notification,
)
from tests.catalogue.tenders import learned

pytestmark = [pytest.mark.fr("FR-025"), pytest.mark.django_db]

TAX = "Valid tax compliance certificate"
ICTA = "ICT Authority accreditation in Systems and Applications"
ODPC = "Valid ODPC registration as a data processor"


def _tier(method: str, key: str) -> str | None:
    checklist = latest(method)
    assert checklist is not None
    entry = next((e for e in checklist.entries() if e.key == key), None)
    return entry.tier if entry else None


def test_version_1_comes_from_the_sample_and_needs_no_census() -> None:
    load_sample()
    versions = MethodChecklistVersion.objects.order_by("method")
    assert [(v.method, v.version) for v in versions] == [
        ("EOI", 1), ("FRAMEWORK", 1), ("OPEN", 1), ("RFP", 1), ("RFQ", 1),
    ]  # fmt: skip
    opened = latest("OPEN")
    assert opened is not None
    assert (
        opened.title == "OPEN checklist, version 1: 11 tenders (sample of 21 tenders)"
    )
    assert (
        "No person has checked the analyses of these 11 sample tenders." in opened.notes
    )
    assert _tier("OPEN", "TAX_COMPLIANCE") == "CORE"
    assert _tier("OPEN", "OEM_CERTIFIED_STAFF") == "CORE"  # 6 of 11
    assert _tier("OPEN", "ODPC_REGISTRATION") is None  # 2 of 11


def test_t06_counts_as_an_rfp_as_the_portal_shows() -> None:
    assert definitions().tenders["T06"].method == "RFP"
    load_sample()
    # With T06 as an open tender ICTA accreditation was 6 of 12 (Core); it is 5 of 11.
    assert _tier("OPEN", "ICTA_ACCREDITATION") == "COMMON"
    rfp = latest("RFP")
    assert rfp is not None
    assert next(e for e in rfp.entries() if e.key == "TAX_COMPLIANCE").frequency == (
        "4 of 4"
    )


def test_few_examples_are_labelled_provisional() -> None:
    load_sample()
    rfq = latest("RFQ")
    assert rfq is not None
    assert rfq.provisional
    assert any("Only 1 tender" in note for note in rfq.notes)
    opened = latest("OPEN")
    assert opened is not None
    assert not opened.provisional


def test_items_keep_question_wording_frequency_and_examples() -> None:
    load_sample()
    row = MethodChecklistItem.objects.get(
        method="OPEN", version=1, item_key="TAX_COMPLIANCE"
    )
    assert row.standard_wording == "Valid Tax Compliance Certificate issued by KRA"
    assert (row.frequency_count, row.sample_size, row.tier) == (11, 11, "CORE")
    assert (row.stage, row.level) == ("MANDATORY", "FIRM")
    assert row.usual_threshold["text"].startswith("Valid at opening")
    version = MethodChecklistVersion.objects.get(method="OPEN", version=1)
    question = version.questions["TAX_COMPLIANCE"]
    assert question.startswith("Is our KRA tax compliance certificate valid")
    examples = version.examples["TAX_COMPLIANCE"]
    assert 2 <= len(examples) <= 3
    assert examples[0]["tender"] == "KE-ICTA-580413-NC-RFB"  # a reference, not T03
    opened = latest("OPEN")
    assert opened is not None
    entry = next(e for e in opened.entries() if e.key == "TAX_COMPLIANCE")
    assert entry.question == question
    assert entry.examples[0].startswith("KE-ICTA-580413-NC-RFB, ")


def test_every_item_is_a_register_key_unknown_until_answered() -> None:
    ComplianceItem.objects.create(key="TAX_COMPLIANCE", held=True)
    load_sample()
    assert ComplianceItem.objects.get(pk="TAX_COMPLIANCE").held is True
    assert ComplianceItem.objects.get(pk="SUBMITTED_BEFORE_DEADLINE").held is None
    created = AuditLog.objects.filter(entity="compliance_item", actor=SYSTEM)
    assert created.filter(entity_id="SUBMITTED_BEFORE_DEADLINE").count() == 1


def test_loading_again_changes_nothing() -> None:
    load_sample()
    load_sample()
    assert MethodChecklistVersion.objects.count() == 5
    assert not Notification.objects.exists()


def test_joining_and_leaving_items_are_announced_on_rebuild() -> None:
    load_sample()
    learned(TAX, ICTA, ODPC)  # an open tender: 12 now
    for _ in range(5):
        learned(TAX, ODPC, method_code="RFQ")  # 6 RFQs now
    rebuild()

    assert _tier("OPEN", "ICTA_ACCREDITATION") == "CORE"  # 6 of 12
    assert _tier("OPEN", "ODPC_REGISTRATION") == "COMMON"  # 3 of 12
    assert _tier("RFQ", "ODPC_REGISTRATION") == "CORE"  # 5 of 6
    assert _tier("RFQ", "AGPO_CERT") is None  # 1 of 6
    assert (
        _tier("RFQ", "INVITED_BY_ENTITY") == "CORE"
    )  # never searched in learned tenders

    told = Notification.objects.filter(template="checklist_changes")
    assert sorted(told.values_list("channel", "recipient")) == [
        ("email", "COMPLIANCE_OFFICER"),
        ("telegram", "OWNER"),
    ]
    text = told[0].payload["text"]
    assert (
        "Valid registration certificate from the Office of the Data Protection Commissioner"
        " now appears in 3 of 12 OPEN tenders: added to the OPEN checklist as Common."
        in text
    )
    assert "now appears in 6 of 12 OPEN tenders: moved from Common to Core" in text
    assert "now appears in 1 of 6 RFQ tenders: removed from the RFQ checklist." in text
    changes = told[0].payload["changes"]
    assert {"method": "RFQ", "key": "AGPO_CERT", "old": "CORE", "new": None} in changes


def test_a_rebuild_makes_new_versions_and_keeps_the_old() -> None:
    load_sample()
    learned(TAX)
    rebuild()
    opened = latest("OPEN")
    assert opened is not None
    assert opened.version == 2
    assert opened.title == (
        "OPEN checklist, version 2: 12 tenders (1 learned by the bot, 11 of the first sample)"
    )
    assert MethodChecklistItem.objects.filter(method="OPEN", version=1).exists()
    assert latest("EOI").version == 2  # type: ignore[union-attr]


def test_a_rebuild_with_nothing_new_announces_nothing() -> None:
    load_sample()
    learned(TAX)
    rebuild()
    assert not Notification.objects.filter(template="checklist_changes").exists()


def test_a_rebuild_without_learned_tenders_changes_nothing() -> None:
    load_sample()
    rebuild()
    assert latest("OPEN").version == 1  # type: ignore[union-attr]


def test_a_method_first_seen_in_learned_tenders_gets_its_checklist() -> None:
    load_sample()
    learned(TAX, method_code="REGISTRATION")
    rebuild()
    registration = latest("REGISTRATION")
    assert registration is not None
    assert registration.version == 1
    assert [e.key for e in registration.entries()] == ["TAX_COMPLIANCE"]
    assert "No person has checked" in " ".join(registration.notes)


def test_a_person_checked_learned_tender_is_said_so() -> None:
    load_sample()
    learned(TAX, method_code="REGISTRATION", checked=True)
    rebuild()
    registration = latest("REGISTRATION")
    assert registration is not None
    assert "A person has checked 1 of the 1 learned tenders." in registration.notes
