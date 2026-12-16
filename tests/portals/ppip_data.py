"""The recorded PPIP answers (tests/fixtures/ppip/README.md) and pages made from them."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "ppip"
PAGE_1 = "active-tenders-page-1.json"
PAGE_2 = "active-tenders-page-2.json"
SYSTEM = "active-tenders-title-system.json"

# The first tender of SYSTEM: ORPP's IPPMS upgrade, Consultancy Services, two documents.
IPPMS_OCID = "ocds-5whusi-315889-ORPP/OT/02/2026-2027"
IPPMS_DOCS = {
    "1631168": "/storage/Documents/1796283208087-tender-notice.pdf",
    "1631198": "/storage/Documents/1796283886995-request-for-proposal-for-provision-for-the-"
    "upgrade-and-enhancement-of-the-integrated-p.pdf",
}


def load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return data


def page_of(
    tenders: list[dict[str, Any]], number: int = 1, last: int = 1
) -> dict[str, Any]:
    """An answer of /api/active-tenders holding these tenders."""
    body = copy.deepcopy(load(SYSTEM))
    body.update(current_page=number, last_page=last, data=tenders, total=len(tenders))
    return body


def tender(name: str = SYSTEM, index: int = 0) -> dict[str, Any]:
    found: dict[str, Any] = copy.deepcopy(load(name)["data"][index])
    return found
