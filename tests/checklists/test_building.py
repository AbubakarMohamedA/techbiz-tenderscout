"""Which items go into a method's checklist, and as what (§15.10.1). No database."""

from __future__ import annotations

from dataclasses import replace

import pytest
from django.conf import settings
from django.test import override_settings

from common.app_config_models import Checklists
from tenderscout.catalogue.counting import Asked, CountedTender
from tenderscout.checklists.counting import ItemDef, Row, build

pytestmark = pytest.mark.fr("FR-025")


def _item(key: str, *, sample: bool = True, learned: bool = True) -> ItemDef:
    return ItemDef(
        key=key,
        question=f"Do we have {key}?",
        stage="MANDATORY",
        level="FIRM",
        wording=key.title(),
        in_sample=sample,
        in_learned=learned,
    )


def _tender(method: str, *keys: str, learned: bool = False) -> CountedTender:
    asks = {key: Asked(citation={"tender": method, "page": 1}) for key in keys}
    return CountedTender(
        method=method, entity_type=None, checked=False, asks=asks, learned=learned
    )


def _ten_rfqs() -> list[CountedTender]:
    """In 6 of them SIX, in 3 THREE, in 1 ONE."""
    return [
        _tender(
            "RFQ",
            *(["SIX"] if n < 6 else []),
            *(["THREE"] if n < 3 else []),
            *(["ONE"] if n < 1 else []),
        )
        for n in range(10)
    ]


ITEMS = [_item("SIX"), _item("THREE"), _item("ONE")]


def _tiers(rows: list[Row]) -> dict[str, str]:
    return {row.key: row.tier for row in rows}


def test_ten_rfqs_six_is_core_three_is_common_one_is_left_out() -> None:
    built = build(_ten_rfqs(), ITEMS)
    assert _tiers(built["RFQ"].rows) == {"SIX": "CORE", "THREE": "COMMON"}
    six = next(row for row in built["RFQ"].rows if row.key == "SIX")
    assert (six.count, six.of) == (6, 10)
    assert len(six.examples) == 3


def test_thresholds_are_read_from_settings() -> None:
    config = settings.TENDERSCOUT_CONFIG
    stricter = Checklists(
        checklist_core_pct=70, checklist_common_pct=40, min_examples_for_own_checklist=5
    )
    changed = replace(
        config, settings=config.settings.model_copy(update={"checklists": stricter})
    )
    with override_settings(TENDERSCOUT_CONFIG=changed):
        built = build(_ten_rfqs(), ITEMS)
    assert _tiers(built["RFQ"].rows) == {"SIX": "COMMON"}
    # the settings file's own values are the blueprint's
    shipped = config.settings.checklists
    assert (shipped.checklist_core_pct, shipped.checklist_common_pct) == (50, 20)


def test_exactly_on_a_threshold_counts_as_reaching_it() -> None:
    tenders = [_tender("OPEN", "HALF", "FIFTH")] + [
        _tender("OPEN", "HALF") for _ in range(4)
    ]
    tenders += [_tender("OPEN") for _ in range(5)]
    built = build(tenders, [_item("HALF"), _item("FIFTH")])
    assert _tiers(built["OPEN"].rows) == {"HALF": "CORE"}  # FIFTH is 1 of 10
    five = tenders[:5]  # FIFTH is 1 of 5: exactly 20%
    assert _tiers(build(five, [_item("FIFTH")])["OPEN"].rows) == {"FIFTH": "COMMON"}


def test_an_item_counts_only_over_the_tenders_searched_for_it() -> None:
    sample = [_tender("OPEN", "FORM") for _ in range(2)]
    learned = [_tender("OPEN", learned=True) for _ in range(8)]
    items = [_item("FORM", learned=False), _item("NEW", sample=False)]
    learned[0].asks["NEW"] = Asked()
    rows = {row.key: row for row in build(sample + learned, items)["OPEN"].rows}
    assert (rows["FORM"].count, rows["FORM"].of) == (2, 2)  # not looked for in learned
    assert "NEW" not in rows  # 1 of 8 learned tenders


def test_methods_that_need_enough_examples_get_no_checklist_below_them() -> None:
    tenders = [_tender("TWO_STAGE", "SIX") for _ in range(4)]
    tenders += [_tender("DIRECT", "SIX") for _ in range(9)]
    tenders += [_tender("EOI", "SIX")]
    tenders += [_tender(None, "SIX")]  # type: ignore[arg-type]
    built = build(tenders, ITEMS)
    assert set(built) == {"EOI"}  # one EOI is enough; four two-stage are not
    tenders.append(_tender("TWO_STAGE", "SIX"))
    assert set(build(tenders, ITEMS)) == {"EOI", "TWO_STAGE"}


def test_rows_say_where_an_item_stands_for_its_method() -> None:
    item = ItemDef(
        key="OEM",
        question="Can we get it?",
        stage="TECHNICAL",
        level="FIRM",
        wording="Manufacturer's authorisation",
        stage_by_method={"RFQ": "MANDATORY"},
        in_sample=True,
        in_learned=True,
    )
    tenders = [_tender("RFQ", "OEM"), _tender("OPEN", "OEM")]
    built = build(tenders, [item])
    assert built["RFQ"].rows[0].stage == "MANDATORY"
    assert built["OPEN"].rows[0].stage == "TECHNICAL"


def test_learned_examples_come_first() -> None:
    tenders = [_tender("OPEN", "SIX", learned=True), *_ten_rfqs()[:6]]
    tenders = [replace_method(t, "OPEN") for t in tenders]
    tenders[0].asks["SIX"].citation = {"tender": "LEARNED", "page": 2}
    row = build(tenders, [_item("SIX")])["OPEN"].rows[0]
    assert row.examples[0]["tender"] == "LEARNED"


def replace_method(tender: CountedTender, method: str) -> CountedTender:
    return replace(tender, method=method)
