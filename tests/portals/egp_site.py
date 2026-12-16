"""A stand-in for egpkenya.go.ke on 127.0.0.1: a small copy of its pages (egp_app.html), whose `/api/`
calls are answered from the recorded fixtures (tests/fixtures/egp/README.md)."""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from tenderscout.db.models import CrawlRun
from tests.portals.site import Answer, Site, as_json

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "egp"
APP = Path(__file__).with_name("egp_app.html")
LIST = "/api/xcommon/get-ten-tab-tender-details"
TYPES = "/api/xcommon/get-master-procurementtype"
DETAILS = "/api/tender/get-tender-details/"
PACK = "/api/tender/download-officer-tender-doc/"
ATTACHMENT = "/api/tender/attachment/"
PER_PAGE = 10

WORKS = 41495  # page 1, open tender, with a document
TYRES = 41410  # page 1, RFQ, no document
CATERING = 41361  # page 2, RFQ, no document
Run = Callable[..., CrawlRun]  # the `run` fixture: run(*wanted Tender IDs)
NOTICES = (41495, 41361, 41449, 41447, 41410)


def load(name: str) -> Any:
    data: Any = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return data


def notice(tender_id: int) -> dict[str, Any]:
    data: dict[str, Any] = load(f"notice-{tender_id}.json")
    return data


def recorded_rows() -> list[dict[str, Any]]:
    """The 20 tenders of the two recorded pages."""
    pages = (load("active-page-1.json"), load("active-page-2.json"))
    return [row for page in pages for row in page["respData"]["tenderDetails"]]


class EgpSite:
    """`rows` is the Active tab; tests change it and `notices` as the portal would."""

    def __init__(self, site: Site) -> None:
        self.site = site
        self.rows = recorded_rows()
        self.notices = {i: notice(i) for i in NOTICES}
        self.list_answers: list[Answer] = []  # given before any real answer
        self.notice_answers: list[Answer] = []
        app = Answer(APP.read_bytes())
        site.serve("/tender", app)
        site.serve_under("/tender/before-view-tender-notice/", app)  # a reload
        site.serve(TYPES, as_json(load("procurement-types.json")))
        site.on_post(LIST, self._list)
        site.on_post(DETAILS, self._details)
        site.on_post(PACK, lambda path, _: self.file(path))
        site.on_post(ATTACHMENT, lambda path, _: self.file(path))

    @staticmethod
    def file(path: str) -> Answer:
        """Stand-in bytes, different for each path."""
        return Answer(b"PK stand-in for " + path.encode(), 200, "application/zip")

    def _list(self, _path: str, asked: dict[str, Any]) -> Answer:
        if self.list_answers:
            return self.list_answers.pop(0)
        start = asked["page"] * PER_PAGE
        body = copy.deepcopy(load("active-page-1.json"))
        body["respData"].update(
            totalCount=len(self.rows),
            totalCountActive=len(self.rows),
            tenderDetails=self.rows[start : start + PER_PAGE],
        )
        return as_json(body)

    def _details(self, path: str, _asked: dict[str, Any]) -> Answer:
        if self.notice_answers:
            return self.notice_answers.pop(0)
        found = re.fullmatch(rf"{DETAILS}0/(\d+)/1/0", path)
        assert found, path
        tender_id = int(found[1])
        return as_json(self.notices.get(tender_id) or self._plain_notice(tender_id))

    def _plain_notice(self, tender_id: int) -> dict[str, Any]:
        """For a listed tender whose notice was not recorded: it repeats the list."""
        (row,) = [r for r in self.rows if r["tenderdetailid"] == tender_id]
        body = notice(WORKS)
        types = {t["procurementType"]: t for t in load("procurement-types.json")}
        body["respData"].update(
            tenderTitle=row["tendertitle"],
            reqBrief=row["tendertitle"],
            tenderRefNo=row["tenderrefno"],
            procuringEntity=row["procuringEntity"],
            procurementType=row["procurementCategory"],
            procurementTypeId=types[row["procurementCategory"]]["procurementTypeId"],
            procuringMethod=row["procurementMethod"],
        )
        return body

    @property
    def pages_asked(self) -> list[int]:
        """The list pages asked for, counted from 1."""
        return [body["page"] + 1 for path, body in self.site.posts if path == LIST]

    @property
    def tabs_asked(self) -> set[str]:
        return {body["tab"] for path, body in self.site.posts if path == LIST}

    def opened(self, tender_id: int) -> int:
        """How often the tender's notice was opened."""
        return self.site.count(f"{DETAILS}0/{tender_id}/1/0")

    def downloaded(self, tender_id: int) -> int:
        return self.site.count(f"{PACK}{tender_id}")
