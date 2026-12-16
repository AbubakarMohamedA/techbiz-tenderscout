"""Work type, named supplier, method note and AGPO reservation without the database (§9.3.1)."""

from __future__ import annotations

import pytest

from tenderscout.facts import SourceKind
from tenderscout.methods import Passage, identify
from tenderscout.triage import (
    Priority,
    RequirementLine,
    TriageInput,
    WorkType,
    decide_work_type,
    triage,
)
from tests.triage.sources import BUILD, passages, title

pytestmark = pytest.mark.fr("FR-074")

W = WorkType


def test_several_systems_take_the_label_of_the_main_one_and_list_the_others() -> None:
    work = decide_work_type(
        "County ICT tender in four lots",
        parts=(
            "Lot 1: Design and development of a revenue collection system",
            "Lot 2: Annual licences for the Oracle database",
            "Lot 3: Supply of servers and storage",
            "Lot 4: Development of the citizen mobile app",
        ),
    )

    assert work.work_type is W.NEW_BUILD
    assert work.main is not None and work.main.name.startswith("Lot 1")
    assert [(s.work_type, s.name[:5]) for s in work.others] == [
        (W.LICENCES_ONLY, "Lot 2"),
        (W.HARDWARE_OR_SERVICE, "Lot 3"),
    ]
    assert not work.nothing_to_build


def test_the_title_decides_and_a_buildable_part_keeps_the_tender_in_the_queue() -> None:
    work = decide_work_type(
        "Supply of Microsoft 365 licences",
        parts=("Lot 2: Development of the staff intranet portal",),
    )

    assert work.work_type is W.NEW_BUILD
    assert [s.work_type for s in work.others] == [W.LICENCES_ONLY]
    assert not work.nothing_to_build


def test_a_title_with_nothing_to_build_and_no_other_system_sets_nothing_to_build() -> (
    None
):
    work = decide_work_type("Provision of web hosting services and SSL certificates")

    assert work.work_type is W.HARDWARE_OR_SERVICE
    assert work.others == ()
    assert work.nothing_to_build
    assert work.main is not None and "hosting" in work.main.quote.lower()


def test_development_asked_in_the_terms_of_reference_outweighs_a_service_title() -> (
    None
):
    tor = Passage(
        "SMS Gateway Setup - Develop and implement a robust SMS gateway for the bank.",
        SourceKind.TOR,
        page=3,
    )
    boilerplate = Passage(
        "services required for the design, development, and implementation of the system",
        SourceKind.TENDER_DOCUMENT,
        page=40,
    )

    work = decide_work_type("Provision of bulk SMS services", passages=[tor])
    unchanged = decide_work_type(
        "Provision of bulk SMS services", passages=[boilerplate]
    )

    assert work.work_type is W.NEW_BUILD
    assert work.main is not None and work.main.source is SourceKind.TOR
    assert work.main.page == 3
    assert [s.work_type for s in work.others] == [W.HARDWARE_OR_SERVICE]
    assert unchanged.work_type is W.HARDWARE_OR_SERVICE


def test_a_title_the_rules_cannot_read_stays_in_the_main_queue() -> None:
    result = triage(TriageInput(title="Tender No. KX/2026/17", method_code="OPEN"))

    assert result.work.work_type is None
    assert not result.nothing_to_build
    assert result.needs_draft and not result.to_digest
    assert result.reason is None


# The work type of each build tender, from its title and its own terms of reference. T08's title
# names a service, but its ToR asks to "develop and implement" the SMS gateway and portal.
BUILD_WORK = {
    "T01": W.NEW_BUILD,
    "T02": W.UPGRADE_EXISTING,
    "T04": W.UPGRADE_EXISTING,
    "T06": W.IMPLEMENT_COTS,
    "T07": W.IMPLEMENT_COTS,
    "T08": W.NEW_BUILD,
    "T09": W.NEW_BUILD,
    "T11": W.IMPLEMENT_COTS,
    "T13": W.SUPPORT_MAINTENANCE,
    "T15": W.LICENCES_ONLY,
    "T16": W.LICENCES_ONLY,
    "T17": W.LICENCES_ONLY,
    "T19": W.IMPLEMENT_COTS,
    "T20": W.HARDWARE_OR_SERVICE,
}


def test_every_build_tender_has_a_known_work_type() -> None:
    assert set(BUILD_WORK) == set(BUILD)


@pytest.mark.parametrize("tid", sorted(BUILD_WORK))
def test_build_tenders_get_their_work_type(tid: str) -> None:
    work = decide_work_type(title(tid), passages=passages(tid))

    assert work.work_type is BUILD_WORK[tid]


def test_methods_that_lock_the_tender_go_to_the_digest_whatever_the_work() -> None:
    result = triage(
        TriageInput(
            title="Design and development of a land information system",
            method_code="DIRECT",
        )
    )

    assert not result.nothing_to_build
    assert result.to_digest and not result.needs_draft
    assert result.reason == "Direct procurement: nothing to bid."


def test_the_named_supplier_is_read_only_for_direct_procurement() -> None:
    text = (
        "The Authority intends to procure the services by direct procurement from"
        " M/s Rafiki Systems Limited, the original developer of the system."
    )
    tor = [Passage(text, SourceKind.TOR, page=2)]

    direct = triage(
        TriageInput(title="Support of the ERP", method_code="DIRECT", passages=tor)
    )
    open_ = triage(
        TriageInput(title="Support of the ERP", method_code="OPEN", passages=tor)
    )

    assert direct.named_supplier == "Rafiki Systems Limited"
    assert direct.reason is not None and "Rafiki Systems Limited" in direct.reason
    assert open_.named_supplier is None


def test_documents_that_agree_on_the_method_give_no_note() -> None:
    texts = [
        Passage("Procurement Method: Open Tender", SourceKind.EGP_COVER, page=1),
        Passage("This is an open national tender.", SourceKind.INVITATION, page=1),
    ]

    result = triage(
        TriageInput(title="Supply of a system", method_code="OPEN", passages=texts)
    )

    assert result.notes == ()


def test_documents_that_disagree_give_a_low_priority_note_with_both_quotes() -> None:
    texts = [
        Passage("Procurement Method: Direct Procurement", SourceKind.EGP_COVER, page=1),
        Passage(
            "The County invites sealed bids by open competitive method.",
            SourceKind.INVITATION,
            page=1,
        ),
    ]
    code = identify(None, texts).code

    [note] = triage(TriageInput(title="x", method_code=code, passages=texts)).notes

    assert note.priority is Priority.LOW
    assert {r.code for r in note.readings} == {"DIRECT", "OPEN"}
    assert "e-GP cover page" in note.text and "invitation to tender" in note.text


def _agpo(text: str, stage: str = "MANDATORY") -> RequirementLine:
    return RequirementLine(stage=stage, requirement_type="AGPO_CERT", text=text)


@pytest.mark.parametrize(
    ("field", "field_group", "lines", "group", "basis"),
    [
        (True, "Youth", [], "AGPO_YOUTH", "FIELD"),
        (True, "Youth", [_agpo("Valid AGPO certificate")], "AGPO_YOUTH", "FIELD"),
        (
            True,
            "Women",
            [_agpo("Valid AGPO certificate (Women)")],
            "AGPO_WOMEN",
            "FIELD",
        ),
        (
            None,
            None,
            [_agpo("AGPO certificate for persons with disability")],
            "AGPO_PWD",
            "DE_FACTO",
        ),
        (False, None, [_agpo("Valid AGPO certificate")], "AGPO_ANY", "DE_FACTO"),
        (
            True,
            "Women",
            [_agpo("Valid AGPO certificate (Youth)")],
            "AGPO_YOUTH",
            "CONFLICT",
        ),
        (
            None,
            None,
            [_agpo("AGPO certificate: Youth; the TDS says PWD")],
            "AGPO_PWD,AGPO_YOUTH",
            "CONFLICT",
        ),
    ],
)
def test_reservation_from_the_field_and_the_mandatory_certificate(
    field: bool | None,
    field_group: str | None,
    lines: list[RequirementLine],
    group: str,
    basis: str,
) -> None:
    result = triage(
        TriageInput(
            title="Supply of a system",
            method_code="OPEN",
            agpo_field=field,
            agpo_field_group=field_group,
            requirements=lines,
        )
    )

    assert result.reservation is not None
    assert (result.reservation.group, result.reservation.basis) == (group, basis)


@pytest.mark.parametrize(
    "line",
    [
        _agpo("AGPO certificate (Youth), if applicable"),
        _agpo("Valid AGPO certificate (Youth)", stage="TECHNICAL"),
        RequirementLine(
            stage="MANDATORY", requirement_type="TAX_COMPLIANCE", text="Tax"
        ),
    ],
)
def test_an_optional_or_unrelated_item_does_not_reserve_the_tender(
    line: RequirementLine,
) -> None:
    result = triage(TriageInput(title="x", method_code="OPEN", requirements=[line]))

    assert result.reservation is None


# T15: the e-GP cover says RFQ, the invitation "open competitive method" (a real disagreement).
# T04's openly advertised RFP and T08's framework are open tenders too: no note.
NOTED = {"T15"}


@pytest.mark.parametrize("tid", BUILD)
def test_only_build_tenders_whose_documents_disagree_get_the_method_note(
    tid: str,
) -> None:
    texts = passages(tid)
    code = identify(None, texts).code

    result = triage(TriageInput(title=title(tid), method_code=code, passages=texts))

    assert bool(result.notes) == (tid in NOTED)
