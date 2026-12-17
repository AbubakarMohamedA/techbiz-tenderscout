"""How the bid must be submitted, read from the notice, the instructions and the portal (§8.3.4, §13.7).

The passages are written for the tests in the wording of Kenyan notices; the entities and addresses
are made up."""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

import pytest

from tenderscout.facts import SourceKind
from tenderscout.methods import Passage
from tenderscout.submission import (
    Channel,
    EgpForm,
    PortalInfo,
    Usual,
    channel_warning,
    egp_form,
    label_text,
    read_submission,
)

pytestmark = pytest.mark.fr("FR-022")

EAT = ZoneInfo("Africa/Nairobi")
CLOSING = dt.datetime(2027, 1, 22, 10, 0, tzinfo=EAT)

PHYSICAL_NOTICE = [
    Passage(
        "Completed tender documents are to be enclosed in plain sealed envelopes marked with"
        " the tender reference number and deposited in the Tender Box at the Lakeside Water"
        " Board reception, 2nd Floor, Maji House, Kisumu so as to be received on or before"
        " 22nd January, 2027 at 10:00 a.m. Tenders will be opened immediately thereafter in"
        " the presence of tenderers who choose to attend the opening at the Board's"
        " Boardroom, Maji House.",
        SourceKind.INVITATION,
        page=1,
        document_id=7,
    ),
    Passage(
        "ITT 22.1 The tenderer shall submit one (1) original and two (2) copies of the"
        " tender.\nITT 22.2 Electronic submission shall not be allowed.",
        SourceKind.TDS,
        page=14,
        document_id=8,
    ),
    Passage(
        "ITT 24.1 The technical and financial proposals shall be placed in separate sealed"
        " envelopes, both inside one sealed outer envelope bearing the warning"
        " “DO NOT OPEN BEFORE 22nd January, 2027 at 10:00 a.m.”\n"
        "ITT 24.3 All pages of the tender shall be serialised and the tender shall be bound.\n"
        "ITT 24.4 A soft copy of the tender on a USB flash disk shall be included in the"
        " envelope marked ORIGINAL.",
        SourceKind.TDS,
        page=15,
        document_id=8,
    ),
]


def egp_forms() -> list[EgpForm]:
    return [
        egp_form(
            "Bidding Form/Non-Financial For.../40001_FORM_OF_TEND....xlsx",
            "FORM OF TENDER",
        ),
        egp_form(
            "Bidding Form/Non-Financial For.../40001_TECHNICAL_EV....xlsx",
            "TECHNICAL EVALUATION FORM",
        ),
        egp_form(
            "Bidding Form/Non-Financial For.../40001_TENDERER_S_I....xlsx",
            "TENDERER'S INFORMATION AND CONFIDENTIAL BUSINESS QUESTIONNAIRE",
        ),
        egp_form(
            "Bidding Form/Financial/40001_PRICE_SCHEDU....xlsx", "PRICE SCHEDULE FORM"
        ),
    ]


EGP_PASSAGES = [
    Passage("Procurement Method:\nOpen Tender", SourceKind.EGP_COVER, page=1),
    Passage(
        "THE PROVISIONS OF CLAUSE 24 SHALL NOT APPLY TO TENDERS SUBMITTED ELECTRONICALLY.",
        SourceKind.TDS,
        page=28,
    ),
    # PPRA's instructions describe paper tenders too; standard text is never read.
    Passage(
        "THE TENDERER SHALL SUBMIT ONE ORIGINAL AND TWO COPIES IN SEPARATE SEALED ENVELOPES"
        " DEPOSITED IN THE TENDER BOX.",
        SourceKind.TEMPLATE,
        page=27,
    ),
]


def test_physical_fixture_yields_venue_copies_envelope_rules_and_label_text() -> None:
    found = read_submission(PHYSICAL_NOTICE)

    assert found.channel is Channel.PHYSICAL
    assert [part.channel for part in found.parts] == [Channel.PHYSICAL]
    assert found.venue is not None
    assert "Tender Box" in found.venue.value
    assert "Maji House" in found.venue.value
    assert (found.venue.document_id, found.venue.page) == (7, 1)
    assert found.venue.quote in " ".join(PHYSICAL_NOTICE[0].text.split())
    assert found.opening_venue is not None
    assert "Boardroom" in found.opening_venue.value
    assert found.copies is not None
    assert found.copies.value == "1 original + 2 copies"
    assert found.copies.page == 14
    rules = " | ".join(rule.quote for rule in found.envelope_rules)
    assert "plain sealed envelopes" in rules
    assert "separate sealed envelopes" in rules
    assert found.soft_copy is not None
    assert "USB" in found.soft_copy.quote
    assert any("serialised" in rule.quote for rule in found.format_rules)
    label = label_text(
        found,
        tender_ref="LWB/T/012/2026-27",
        title="Supply of a billing system",
        closing_at=CLOSING,
    )
    assert label.splitlines() == [
        "TENDER NO. LWB/T/012/2026-27",
        "SUPPLY OF A BILLING SYSTEM",
        "DO NOT OPEN BEFORE 22nd January, 2027 at 10:00 a.m.",
    ]


def test_egp_fixture_yields_envelope_and_form_names() -> None:
    found = read_submission(EGP_PASSAGES, portal=PortalInfo("EGP"), forms=egp_forms())

    assert found.channel is Channel.EGP
    assert found.egp_envelopes() == {
        "Non-Financial Forms": [
            "Form of Tender",
            "Technical Evaluation Form",
            "Tenderer's Information and Confidential Business Questionnaire",
        ],
        "Financial": ["Price Schedule Form"],
    }
    # Paper rules of the standard instructions do not apply on e-GP.
    assert found.copies is None
    assert found.envelope_rules == []
    assert found.venue is None


def test_mixed_submission_is_recorded_with_each_parts_channel() -> None:
    passages = [
        Passage(
            "Tenders shall be submitted online through the e-GP portal before the closing"
            " date. In addition, one hard copy of the tender shall be delivered to the Supply"
            " Chain Office, Room 12, County Headquarters, Nyeri, by the closing date.",
            SourceKind.TDS,
            page=9,
            document_id=3,
        )
    ]

    found = read_submission(passages, portal=PortalInfo("EGP"))

    assert found.channel is Channel.MIXED
    assert [part.channel for part in found.parts] == [Channel.EGP, Channel.PHYSICAL]
    online, paper = found.parts
    assert online.cite is not None and "e-GP portal" in online.cite.quote
    assert paper.cite is not None and "hard copy" in paper.cite.quote
    assert paper.what == "hard copy"
    assert (paper.cite.document_id, paper.cite.page) == (3, 9)


def test_entitys_usual_channel_differs_so_a_warning_is_produced() -> None:
    usual = Usual(Channel.PHYSICAL, tenders=5, of=6)

    warning = channel_warning(Channel.EGP, usual, entity="Lakeside Water Board")

    assert warning is not None
    assert "Lakeside Water Board" in warning
    assert "5 of its last 6" in warning
    assert "physical" in warning
    assert "e-GP" in warning
    assert (
        channel_warning(Channel.PHYSICAL, usual, entity="Lakeside Water Board") is None
    )
    assert channel_warning(Channel.EGP, None, entity="Lakeside Water Board") is None


# Beyond the list: what §8.3.4 and §13.7 also ask for.


def test_email_submission_gives_address_subject_and_size_limit() -> None:
    passages = [
        Passage(
            "Bids shall be submitted by email to tenders@lakeside.example.org with the subject"
            " line “LWB/RFQ/004 - Website redesign”. Attachments shall not exceed 10 MB.",
            SourceKind.INVITATION,
            page=1,
        )
    ]

    found = read_submission(passages)

    assert found.channel is Channel.EMAIL
    assert found.email is not None
    assert found.email.value == "tenders@lakeside.example.org"
    assert found.email_subject is not None
    assert found.email_subject.value == "LWB/RFQ/004 - Website redesign"
    assert found.file_limit is not None
    assert found.file_limit.value == "10 MB"


def test_ppip_written_method_and_venue_give_physical_when_documents_are_silent() -> (
    None
):
    found = read_submission(
        [], portal=PortalInfo("PPIP", methods=("written",), venue="Maji House, Room 4")
    )

    assert found.channel is Channel.PHYSICAL
    assert found.venue is not None
    assert found.venue.value == "Maji House, Room 4"
    assert found.venue.source is SourceKind.PORTAL_NOTICE


def test_ppip_online_venue_is_not_a_delivery_venue() -> None:
    found = read_submission([], portal=PortalInfo("PPIP", venue="ONLINE"))

    assert found.channel is None
    assert found.venue is None


def test_documents_that_forbid_electronic_submission_win_over_the_portal() -> None:
    found = read_submission(PHYSICAL_NOTICE, portal=PortalInfo("EGP"))

    assert found.channel is Channel.PHYSICAL
    assert found.note is not None
    assert "e-GP" in found.note
    assert "Electronic submission shall not be allowed" in found.note


def test_nothing_known_gives_no_channel() -> None:
    found = read_submission([Passage("Supply of a system.", SourceKind.TOR, page=1)])

    assert found.channel is None
    assert found.parts == []


def test_an_egp_form_without_a_title_is_marked_confirm_on_egp() -> None:
    form = egp_form("Bidding Form/Non-Financial For.../40001_FORM_X.xlsx", None)
    other = egp_form("Somewhere/else.xlsx", "SCHEDULE OF REQUIREMENT FORM")

    found = read_submission([], portal=PortalInfo("EGP"), forms=[form, other])

    assert found.egp_envelopes() == {
        "Non-Financial Forms": ["Confirm on e-GP"],
        "Confirm on e-GP": ["Schedule of Requirement Form"],
    }


def test_copies_in_words_and_figures() -> None:
    passages = [
        Passage(
            "The number of copies is: original plus three (3) copies.",
            SourceKind.TDS,
            page=2,
        ),
        Passage(
            "Tenders shall be hand delivered to the Procurement Office, Block B, Embu.",
            SourceKind.INVITATION,
            page=1,
        ),
    ]

    found = read_submission(passages)

    assert found.channel is Channel.PHYSICAL
    assert found.copies is not None and found.copies.value == "1 original + 3 copies"
    assert found.venue is not None
    assert found.venue.value == "the Procurement Office, Block B, Embu"


def test_not_applicable_copies_are_not_read() -> None:
    passages = [
        Passage(
            "The number of copies of the tender to be completed and returned shall be: NOT"
            " APPLICABLE.",
            SourceKind.TDS,
            page=2,
        )
    ]

    assert read_submission(passages, portal=PortalInfo("EGP")).copies is None
