"""The Active tab of e-GP's tender list, page by page (§6.2.3 steps 1 and 2).

"Go Back" on a notice always shows page 1, so the list remembers where each tender was and turns
to that page again when its row is needed (ADR 0032). Every page is reached by clicking.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from urllib.parse import urlsplit

from asgiref.sync import sync_to_async
from playwright.async_api import Locator, Response

from tenderscout.portals.base import PageFailed
from tenderscout.portals.browser import PortalBrowser
from tenderscout.portals.egp.parse import (
    TEN_TAB,
    TYPES,
    ListPage,
    changed,
    parse_categories,
    parse_list,
)
from tenderscout.portals.types import TenderStub

LIST_PAGE = "/tender"
NOTICE_PAGE = "app-view-tender-notice"
# Label and value of every field the notice page shows.
SHOWN_JS = """groups => groups.map(group => {
  const label = group.querySelector('label');
  const value = label && label.nextElementSibling;
  return value ? [label.innerText, value.innerText] : null;
}).filter(Boolean)"""
PER_PAGE = 10
ACTIVE_TAB = "1"


@dataclass(frozen=True)
class _Shown:
    """The list page the browser shows now."""

    number: int
    page: ListPage

    @property
    def last(self) -> int:
        return max(1, -(-self.page.total // PER_PAGE))

    def has(self, stub: TenderStub) -> bool:
        return any(s.portal_key == stub.portal_key for s in self.page.stubs)


class ActiveList:
    def __init__(self, browser: PortalBrowser) -> None:
        self._browser = browser
        self._list: _Shown | None = None  # None: a notice, or an unknown state
        self._category_ids: dict[str, int] = {}  # the portal's lookup
        self._listed_on: dict[str, int] = {}  # tender → list page
        self.drift: list[str] = []  # rows that could not be read

    async def open(self) -> None:
        """The Tenders page, which shows page 1 of the Active tab."""
        self._list = None
        await self._browser.goto(LIST_PAGE, expects=(TEN_TAB, TYPES))
        lookup = (await self._browser.read(TYPES)).responses
        self._category_ids = parse_categories(lookup[-1].body if lookup else None)
        self._list = await self._read_list(1)
        await self._browser.screenshot("egp-active")

    async def tenders(self) -> AsyncIterator[TenderStub]:
        """Every tender of the tab, once."""
        number = 1
        while True:
            shown = await self._turn_to(number)
            self.drift += [f"page {number}: {p}" for p in shown.page.drift]
            # A tender published meanwhile pushes the last row of a page to the next one.
            new = [s for s in shown.page.stubs if s.portal_key not in self._listed_on]
            for stub in shown.page.stubs:
                self._listed_on[stub.portal_key] = number
            await sync_to_async(self._browser.run.progress)(tenders_seen=len(new))
            for stub in new:
                yield stub
            if number >= shown.last:
                return
            number += 1

    def left(self) -> None:
        """The browser goes to another page: the list is not shown any more."""
        self._list = None

    async def row(self, stub: TenderStub) -> Locator:
        """The tender's row, on the page where it was listed or one next to it: new tenders
        push it down, closed ones let it move up."""
        listed_on = self._listed_on.get(stub.portal_key, 1)
        for number in (listed_on, listed_on + 1, listed_on - 1):
            if number < 1 or (self._list and number > self._list.last):
                continue
            if (await self._turn_to(number)).has(stub):
                self._listed_on[stub.portal_key] = number
                page = self._browser.page
                tender_id = page.locator(".index").get_by_text(
                    stub.portal_key, exact=True
                )
                return page.locator(".custom-card").filter(has=tender_id)
        raise PageFailed("the tender is no longer where it was listed", retry=False)

    async def _turn_to(self, number: int) -> _Shown:
        if self._list is None:
            await self._to_first_page()
        if self._list is None or self._list.number != number:
            await self._turn(number)
        if self._list is None:
            raise AssertionError("a list page is shown or an error was raised")
        return self._list

    async def _to_first_page(self) -> None:
        back = self._browser.page.locator(f"{NOTICE_PAGE} a.go-back-text")
        if not await back.count():  # no notice, or one that never loaded
            await self.open()
            return
        await self._browser.click(back, expects=TEN_TAB)
        self._list = await self._read_list(1)

    async def _turn(self, number: int) -> None:
        """Click "Next" for the next page, else "Go to page". A second try always names the
        page: "Next" could skip one if the portal had already moved on."""
        pager = self._browser.page.locator(".pagination-inner")
        step = self._list is not None and number == self._list.number + 1
        self._list = None

        async def turn() -> None:
            nonlocal step
            if step:
                step = False
                target = pager.get_by_label("Next")
            else:
                await pager.locator("#gotoPage").fill(str(number))
                target = pager.locator("#btnGoto")
            await target.scroll_into_view_if_needed()
            async with self._browser.page.expect_response(_is_list):
                await target.click()

        await self._browser.visit(turn, expects=TEN_TAB)
        self._list = await self._read_list(number)

    async def _read_list(self, number: int) -> _Shown:
        data = await self._browser.read(TEN_TAB)
        bodies = [r.body for r in data.responses if _asks_for(r.sent, number)]
        if not bodies:
            raise changed(TEN_TAB, f"no JSON answer for page {number}")
        shown = _Shown(number, parse_list(bodies[-1], self._category_ids))
        if not shown.page.stubs and number < shown.last:
            raise changed(TEN_TAB, f"page {number} of {shown.last} is empty")
        return shown


def _is_list(response: Response) -> bool:
    return urlsplit(response.url).path == TEN_TAB


def _asks_for(sent: str | None, number: int) -> bool:
    """The answer does not say which page it is; the question does, counted from 0."""
    try:
        asked = json.loads(sent or "")
    except ValueError:
        return False
    return (
        isinstance(asked, dict)
        and asked.get("page") == number - 1
        and str(asked.get("tab")) == ACTIVE_TAB
    )
