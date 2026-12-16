"""Method identification from the portal field and the documents' words (blueprint §9.7.1–9.7.2)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tenderscout.facts import SourceKind
from tenderscout.methods import Passage, identify

pytestmark = pytest.mark.fr("FR-021")

CASES = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "methods" / "cases.json").read_text(
        encoding="utf-8"
    )
)["cases"]
TWO_STAGE = (
    "Tenders are invited by two-stage tendering: stage one asks for technical"
    " proposals without prices."
)


def passages(case: dict[str, Any]) -> list[Passage]:
    return [
        Passage(p["text"], SourceKind(p["source"]), page=p["page"], document_id=7)
        for p in case["passages"]
    ]


def test_each_of_8_or_more_method_fixtures_gets_the_right_label() -> None:
    methods = {case["expected"] for case in CASES}
    right = [
        c["id"]
        for c in CASES
        if identify(c["field"], passages(c)).code == c["expected"]
    ]
    wrong = sorted({c["id"] for c in CASES} - set(right))

    assert len(methods) >= 8
    assert len(right) / len(CASES) >= 0.95, f"wrong: {wrong}"


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_method_fixture(case: dict[str, Any]) -> None:
    assert identify(case["field"], passages(case)).code == case["expected"]


def test_notice_of_intention_to_use_single_source_is_act_now() -> None:
    notice = Passage(
        "Notice of intention to use single-source selection for the upgrade of the"
        " revenue system by its original developer.",
        SourceKind.PORTAL_NOTICE,
        page=1,
    )

    decision = identify(None, [notice])

    assert decision.code == "SINGLE_SOURCE_INTENT"
    assert decision.label == "SINGLE-SOURCE INTENT"
    assert decision.act_now
    assert decision.cue is not None
    assert "intention to use single-source" in decision.cue.quote.casefold()


def test_open_tender_field_with_two_stage_documents_is_two_stage_with_a_note() -> None:
    invitation = Passage(TWO_STAGE, SourceKind.INVITATION, page=2, document_id=11)

    decision = identify("Open Tender", [invitation])

    assert decision.code == "TWO_STAGE"
    assert decision.label == "TWO-STAGE"
    assert decision.by == "DOCUMENTS"
    assert decision.field_code == "OPEN"
    assert decision.note is not None
    assert "Open Tender" in decision.note
    assert "two-stage tendering" in decision.note
    assert "invitation to tender, page 2" in decision.note
    assert decision.cue is not None
    assert (decision.cue.document_id, decision.cue.page) == (11, 2)


def test_field_and_documents_that_agree_need_no_note() -> None:
    cover = Passage("Procurement Method: Open Tender", SourceKind.EGP_COVER, page=1)

    decision = identify("Open Tender", [cover])

    assert (decision.code, decision.by, decision.note) == ("OPEN", "FIELD", None)


def test_open_wording_in_documents_does_not_override_the_field() -> None:
    """PPRA's invitation says "open competitive method" even in RFQ documents (T15)."""
    words = Passage("Open national tendering is used.", SourceKind.INVITATION, page=1)

    decision = identify("Request for Quotation", [words])

    assert (decision.code, decision.label, decision.note) == ("RFQ", "🔒 RFQ", None)
    assert decision.invitation_only


def test_method_named_on_the_e_gp_cover_beats_a_mention_elsewhere() -> None:
    mention = Passage(
        "Submit the request for proposal forms.", SourceKind.TENDER_DOCUMENT, page=1
    )
    cover = Passage(
        "Procurement Method : Direct Procurement", SourceKind.EGP_COVER, page=1
    )

    decision = identify(None, [mention, cover])

    assert decision.code == "DIRECT"
    assert decision.by == "DOCUMENTS"
    assert not decision.act_now


def test_more_specific_wording_beats_a_method_name() -> None:
    passages_ = [
        Passage("REQUEST FOR PROPOSALS", SourceKind.EGP_COVER, page=1),
        Passage(TWO_STAGE, SourceKind.TENDER_DOCUMENT, page=3),
    ]

    assert identify(None, passages_).code == "TWO_STAGE"


def test_wording_late_in_an_ordinary_document_is_not_read() -> None:
    """Only the places a notice names its method are read: cover pages and notice sections."""
    late = Passage(TWO_STAGE, SourceKind.TENDER_DOCUMENT, page=40)
    tds = Passage(TWO_STAGE, SourceKind.TDS, page=40)

    assert identify("Open Tender", [late]).code == "OPEN"
    assert identify("Open Tender", [tds]).code == "TWO_STAGE"


def test_unknown_portal_value_without_documents_gives_no_method_and_says_why() -> None:
    decision = identify("Something New", [])

    assert decision.code is None
    assert decision.label is None
    assert decision.note is not None
    assert "Something New" in decision.note
    assert "config/methods.yaml" in decision.note


def test_unknown_portal_value_is_named_when_the_documents_decide() -> None:
    cover = Passage("REQUEST FOR QUOTATION", SourceKind.INVITATION, page=1)

    decision = identify("Something New", [cover])

    assert decision.code == "RFQ"
    assert decision.note is not None
    assert "Something New" in decision.note


def test_no_field_and_no_words_gives_no_method() -> None:
    decision = identify(None, [Passage("Supply of laptops.", SourceKind.INVITATION)])

    assert (decision.code, decision.by, decision.note, decision.cue) == (
        None,
        None,
        None,
        None,
    )


def test_portal_values_seen_in_the_recorded_samples_are_mapped() -> None:
    """PPIP's and e-GP's method values in portal-samples (15 Dec 2026)."""
    seen = {
        "Open Tender": "OPEN",
        "Request for Quotation": "RFQ",
        "Request for Quotations": "RFQ",
        "Request for Proposals": "RFP",
        "Expression of Interest": "EOI",
        "Framework Agreement": "FRAMEWORK",
        "Framework Agreements": "FRAMEWORK",
        "Restricted Tender": "RESTRICTED",
        "Restricted Tendering": "RESTRICTED",
        "Direct Procurement": "DIRECT",
        "Specially Permitted Method": "OTHER",
    }

    assert {value: identify(value, []).code for value in seen} == seen


def test_the_quote_is_the_sentence_with_the_words() -> None:
    text = "Section 1. Invitation. " + TWO_STAGE + " Closing on 3 March."

    decision = identify(None, [Passage(text, SourceKind.INVITATION, page=1)])

    assert decision.cue is not None
    assert (
        decision.cue.quote
        == "Tenders are invited by two-stage tendering: stage one asks"
        " for technical proposals without prices."
    )


def test_a_long_line_without_sentence_ends_is_quoted_by_its_words() -> None:
    text = "x " * 400 + "framework agreement " + "y " * 400

    decision = identify(None, [Passage(text, SourceKind.INVITATION, page=1)])

    assert decision.cue is not None
    assert decision.cue.quote == "framework agreement"


def test_a_cover_line_with_an_unmapped_method_is_not_a_cue() -> None:
    cover = Passage("Procurement Method: Something Odd", SourceKind.EGP_COVER, page=1)

    assert identify("Open Tender", [cover]).cue is None
