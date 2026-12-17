"""The documents of the analysed build tenders give the channel the fixtures give. The texts are
third-party documents outside Git: `GOLDEN_SOURCE_DIR` names them, and only an explicit `none` skips
this. Held-back tenders are not read (tests/golden/README.md).

The portal is what the pack shows: a tender with e-GP's bidding-form workbooks came from e-GP."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from tenderscout.submission import Channel, PortalInfo, read_submission
from tests.triage.sources import BUILD, ROOT, expected, passages

pytestmark = pytest.mark.fr("FR-022")


def _texts(tid: str) -> Path:
    setting = os.environ.get("GOLDEN_SOURCE_DIR", "")
    folder = Path(setting) if setting else ROOT / "data" / "golden-sources"
    return folder / tid / "text"


def _portal(tid: str) -> PortalInfo:
    on_egp = any(_texts(tid).glob("Bidding_Form_*"))
    return PortalInfo("EGP" if on_egp else None)


@pytest.mark.parametrize("tid", BUILD)
def test_build_tender_gets_the_fixtures_channel(tid: str) -> None:
    texts = passages(tid)  # skips when GOLDEN_SOURCE_DIR=none

    found = read_submission(texts, portal=_portal(tid))

    assert found.channel is not None
    assert found.channel.value == expected(tid)["submission"]["channel"]


def test_t04_physical_details_from_its_notice_and_data_sheet() -> None:
    found = read_submission(passages("T04"), portal=_portal("T04"))

    assert found.channel is Channel.PHYSICAL
    assert found.venue is not None and "Tender Box" in found.venue.value
    assert "Lion Place" in found.venue.value
    assert found.copies is not None and found.copies.value.startswith("1 original")
    assert found.opening_venue is not None and "Boardroom" in found.opening_venue.value
    assert any("separate" in rule.quote for rule in found.envelope_rules)
    assert found.label is not None and "DO NOT OPEN" in found.label.quote.upper()
