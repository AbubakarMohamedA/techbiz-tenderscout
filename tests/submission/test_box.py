"""The "How to submit" box (§8.3.4) and the printable envelope label (§13.7 B)."""

from __future__ import annotations

import pytest

from tenderscout.facts import SourceKind
from tenderscout.methods import Passage
from tenderscout.submission import (
    PortalInfo,
    how_to_submit,
    label_text,
    read_submission,
)
from tests.submission.test_read import CLOSING, EGP_PASSAGES, PHYSICAL_NOTICE, egp_forms

pytestmark = pytest.mark.fr("FR-022")


def test_label_of_a_tender_that_wants_only_number_and_title() -> None:
    passages = [
        Passage(
            "Completed tender documents are to be enclosed in plain sealed envelopes clearly"
            " bearing only tender number and title and deposited in the tender box at the"
            " reception, Upper Hill, Nairobi.",
            SourceKind.INVITATION,
            page=1,
        )
    ]
    found = read_submission(passages)

    label = label_text(
        found, tender_ref="X/1", title="Records system", closing_at=CLOSING
    )

    assert label.splitlines() == ["TENDER NO. X/1", "RECORDS SYSTEM"]


def test_label_without_document_wording_uses_the_closing_time() -> None:
    found = read_submission(
        [
            Passage(
                "Tenders shall be deposited in the tender box at County Hall, Nyeri.",
                SourceKind.INVITATION,
                page=1,
            )
        ]
    )

    label = label_text(
        found, tender_ref=None, title="Records system", closing_at=CLOSING
    )

    assert label.splitlines() == [
        "RECORDS SYSTEM",
        "DO NOT OPEN BEFORE Fri 22 Jan 2027, 10:00 EAT",
    ]


def test_how_to_submit_box_for_a_physical_tender_cites_every_line_it_read() -> None:
    found = read_submission(PHYSICAL_NOTICE)

    box = how_to_submit(
        found,
        closing_at=CLOSING,
        tender_ref="LWB/T/012/2026-27",
        title="Supply of a billing system",
        warning="Unusual for the Board: usually e-GP.",
    )

    text = "\n".join(line.text for line in box)
    assert box[0].text == "Channel: physical delivery in sealed envelopes (not on e-GP)"
    assert box[1].text == "Unusual for the Board: usually e-GP."
    assert "Deadline: Fri 22 Jan 2027, 10:00 EAT" in text
    assert "Deliver to: " in text and "Tender Box" in text
    assert "Copies: 1 original + 2 copies" in text
    assert "Label: TENDER NO. LWB/T/012/2026-27 / SUPPLY OF A BILLING SYSTEM" in text
    assert "Opening: " in text
    read_lines = [line for line in box if line.text.startswith(("Deliver", "Copies"))]
    assert all(line.cite is not None for line in read_lines)


def test_how_to_submit_box_for_egp_lists_envelopes_forms_and_the_account_reminder() -> (
    None
):
    found = read_submission(EGP_PASSAGES, portal=PortalInfo("EGP"), forms=egp_forms())

    box = [line.text for line in how_to_submit(found, closing_at=None)]

    assert box[0] == "Channel: online on e-GP"
    assert "Deadline: not known: confirm on the portal" in box
    assert (
        "Non-Financial Forms: Form of Tender; Technical Evaluation Form; Tenderer's"
        " Information and Confidential Business Questionnaire" in box
    )
    assert "Financial: Price Schedule Form" in box
    assert any("registered supplier account" in line for line in box)
    assert any("24 hours early" in line for line in box)


def test_how_to_submit_box_for_egp_without_forms_asks_to_confirm() -> None:
    found = read_submission([], portal=PortalInfo("EGP"))

    box = [line.text for line in how_to_submit(found, closing_at=CLOSING)]

    assert "Envelopes and forms: confirm on e-GP" in box


def test_how_to_submit_box_for_email_mixed_and_unknown() -> None:
    email = read_submission(
        [
            Passage(
                "Quotations shall be submitted via email to rfq@board.example.org.",
                SourceKind.INVITATION,
                page=1,
            )
        ]
    )
    mixed = read_submission(
        [
            Passage(
                "Tenders shall be submitted online through the e-GP portal. In addition,"
                " a hard copy shall be delivered to the tender box at County Hall.",
                SourceKind.TDS,
                page=3,
            )
        ]
    )
    unknown = read_submission([])

    email_box = [line.text for line in how_to_submit(email, closing_at=CLOSING)]
    mixed_box = [line.text for line in how_to_submit(mixed, closing_at=CLOSING)]
    unknown_box = [line.text for line in how_to_submit(unknown, closing_at=CLOSING)]

    assert email_box[0] == "Channel: by email (not on e-GP)"
    assert "Email to: rfq@board.example.org" in email_box
    assert mixed_box[0] == "Channel: mixed: online on e-GP + hard copy delivered"
    assert unknown_box[0] == "Channel: not stated: confirm in the tender documents"
