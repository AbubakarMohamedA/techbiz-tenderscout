"""The category gate (§9.0): which listed tenders are worth recording, decided before any download.

    admitted = await CategoryGate(keywords, run_id).admit(stub, read_notice)

Services go on to the classifier (FR-017). Goods are judged by their words: software or unclear
ones are kept, clearly other ones dropped. Works are dropped. A call for supplier registration is
kept in every category (§9.5). Every drop is written to the audit log, once (ADR 0034).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, replace
from enum import StrEnum

from asgiref.sync import sync_to_async

from common.app_config_models import KeywordsConfig
from tenderscout import audit
from tenderscout.db.models import AuditLog, TenderSource
from tenderscout.portals import by_hand
from tenderscout.portals.types import TenderStub

ENTITY = "listed_tender"  # a dropped tender has no row of its own

# The tender with its notice, where the portal has one that can be read without a download.
ReadNotice = Callable[[TenderStub], Awaitable[TenderStub]]


class Category(StrEnum):
    """Named as `portal_category` in the golden fixtures."""

    GOODS = "GOODS"
    WORKS = "WORKS"
    CONSULTANCY = "CONSULTANCY"
    NON_CONSULTANCY = "NON_CONSULTANCY"


# The portals' lookups as recorded on 15 December 2026. Beware: 3 and 4 are swapped.
CATEGORY_IDS = {
    "EGP": {
        1: Category.GOODS,
        2: Category.WORKS,
        3: Category.CONSULTANCY,
        4: Category.NON_CONSULTANCY,
    },
    "PPIP": {
        1: Category.GOODS,
        2: Category.WORKS,
        3: Category.NON_CONSULTANCY,
        4: Category.CONSULTANCY,
    },
}


def category_of(stub: TenderStub) -> Category | None:
    """By the portal's ID, never by its text. None: an ID we do not know."""
    if stub.category_id is None:
        return None
    return CATEGORY_IDS[stub.portal].get(stub.category_id)


class Verdict(StrEnum):
    KEEP = "KEEP"
    UNCLEAR = "UNCLEAR"  # kept, unless the notice makes it clear
    DROP = "DROP"


@dataclass(frozen=True)
class Judgement:
    verdict: Verdict
    reason: str
    registration_call: bool = False


class Rules:
    """The gate's table (§9.0) with the words of config/keywords.yaml."""

    def __init__(self, keywords: KeywordsConfig) -> None:
        self._registration = _any_of(keywords.registration_call)
        self._software = _any_of([*keywords.include, *keywords.include_more])
        self._other = _any_of(keywords.exclude)
        self.version = _digest(keywords.model_dump())

    def judge(self, stub: TenderStub) -> Judgement:
        """By category, title and, where there is one, description."""
        text = _plain(f"{stub.title} | {stub.description or ''}")
        if found := self._registration.search(text):
            reason = f"Registration call: {found[0]!r}"
            return Judgement(Verdict.KEEP, reason, registration_call=True)
        category = category_of(stub)
        if category is Category.WORKS:
            return Judgement(Verdict.DROP, "Works")
        if category is Category.GOODS:
            return self._by_words("Goods", text)
        if category is None:
            return self._by_words("Unknown category", text)
        return Judgement(Verdict.KEEP, "Services")

    def by_words(self, text: str) -> Judgement:
        """By the include and exclude words alone, as the classifier does (§9.1 step 1)."""
        text = _plain(text)
        # "system" in "water supply system" says nothing about software.
        if found := self._software.search(self._other.sub("|", text)):
            return Judgement(Verdict.KEEP, f"may be software: {found[0]!r}")
        if found := self._other.search(text):
            return Judgement(Verdict.DROP, f"clearly not software: {found[0]!r}")
        return Judgement(Verdict.UNCLEAR, "unclear")

    def _by_words(self, kind: str, text: str) -> Judgement:
        judged = self.by_words(text)
        return replace(judged, reason=f"{kind}, {judged.reason}")


class CategoryGate:
    """The rules for one run, with what earlier runs decided."""

    def __init__(self, keywords: KeywordsConfig, run_id: int) -> None:
        self._rules = Rules(keywords)
        self._run_id = run_id

    async def admit(
        self, stub: TenderStub, read_notice: ReadNotice | None = None
    ) -> TenderStub | None:
        """The tender to record, or None when it is dropped. The notice is read only if the
        list leaves it unclear, and not again after it led to a drop."""
        judged = self._rules.judge(stub)
        admitted = stub
        if judged.verdict is not Verdict.KEEP:
            # We follow it already, perhaps because a person supplied it.
            if await sync_to_async(_is_recorded)(stub):
                return stub
            if await sync_to_async(self._was_dropped)(stub):
                return None
        if judged.verdict is Verdict.UNCLEAR and read_notice is not None:
            admitted = await read_notice(stub)
            judged = self._rules.judge(admitted)
        if judged.verdict is Verdict.DROP:
            await sync_to_async(self._log_drop)(stub, admitted, judged)
            return None
        return replace(admitted, registration_call=judged.registration_call)

    def _basis(self, stub: TenderStub) -> str:
        """Changes when the portal's list or our keywords change: then it is judged anew."""
        listed = [stub.category_id, stub.title, stub.description]
        return _digest([*listed, self._rules.version])

    def _was_dropped(self, stub: TenderStub) -> bool:
        last = (
            AuditLog.objects.filter(entity=ENTITY, entity_id=_key(stub))
            .order_by("-id")
            .first()
        )
        return last is not None and last.details["basis"] == self._basis(stub)

    def _log_drop(
        self, listed: TenderStub, judged_on: TenderStub, judged: Judgement
    ) -> None:
        audit.record(
            audit.Action.DECISION,
            actor=audit.SYSTEM,
            entity=ENTITY,
            entity_id=_key(listed),
            details={
                "decision": "DROPPED",
                "category": judged_on.category,
                "category_id": judged_on.category_id,
                "reason": judged.reason,
                "title": listed.title,
                "run_id": self._run_id,
                "basis": self._basis(listed),
            },
        )


def _key(stub: TenderStub) -> str:
    return f"{stub.portal}:{stub.portal_key}"


def _is_recorded(stub: TenderStub) -> bool:
    keys = [stub.portal_key]
    if reference := by_hand.normalise_ref(stub.tender_ref or ""):
        keys.append(by_hand.reference_key(reference))
    return TenderSource.objects.filter(portal=stub.portal, portal_key__in=keys).exists()


def _plain(text: str) -> str:
    """Lower case, with spaces, hyphens, dashes, slashes and underscores all one space."""
    return re.sub(r"[\s\-‐-―/_]+", " ", text).strip().casefold()


def _any_of(terms: Iterable[str]) -> re.Pattern[str]:
    """Any of the terms as whole words, the longest one first."""
    words = sorted((re.escape(_plain(t)) for t in terms), key=len, reverse=True)
    return re.compile(rf"(?<!\w)(?:{'|'.join(words)})(?!\w)")


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value).encode()).hexdigest()[:16]
