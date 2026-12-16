"""What a tender really asks for: its work type (blueprint §9.3.1).

Word rules, no Claude call (ADR 0025). Each system the tender names gets a type: the title, each
lot or item, and any software the tender's own terms of reference ask to be developed. The title's
type is the main one; when the title names nothing to build but another system is buildable, that
system is the main one, because a buildable part is an opportunity (§9.4: a missed opportunity costs
more than an extra alert). The other types are listed.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from tenderscout.facts import SourceKind
from tenderscout.methods import Passage


class WorkType(StrEnum):
    """`tender.work_type`; the `build_type` of the analysed tenders (tests/golden)."""

    NEW_BUILD = "NEW_BUILD"
    UPGRADE_EXISTING = "UPGRADE_EXISTING"
    CUSTOMISE_COTS = "CUSTOMISE_COTS"
    IMPLEMENT_COTS = "IMPLEMENT_COTS"
    SUPPORT_MAINTENANCE = "SUPPORT_MAINTENANCE"
    LICENCES_ONLY = "LICENCES_ONLY"
    HARDWARE_OR_SERVICE = "HARDWARE_OR_SERVICE"

    @classmethod
    def buildable(cls) -> frozenset[WorkType]:
        return frozenset(cls) - NOTHING_TO_BUILD

    @property
    def words(self) -> str:
        """For the digest: "licences only"."""
        return _WORDS[self]


NOTHING_TO_BUILD = frozenset(
    {
        WorkType.LICENCES_ONLY,
        WorkType.SUPPORT_MAINTENANCE,
        WorkType.HARDWARE_OR_SERVICE,
    }
)
_WORDS = {
    WorkType.NEW_BUILD: "new system to build",
    WorkType.UPGRADE_EXISTING: "upgrade of an existing system",
    WorkType.CUSTOMISE_COTS: "customisation of a product",
    WorkType.IMPLEMENT_COTS: "implementation of a product",
    WorkType.SUPPORT_MAINTENANCE: "support and maintenance",
    WorkType.LICENCES_ONLY: "licences only",
    WorkType.HARDWARE_OR_SERVICE: "hardware or a service",
}


@dataclass(frozen=True)
class System:
    """One thing the tender asks for, with the words that gave its type."""

    name: str
    work_type: WorkType
    quote: str
    source: SourceKind | None = None  # None: the title or a lot
    page: int | None = None


@dataclass(frozen=True)
class WorkTypeDecision:
    main: System | None
    others: tuple[System, ...] = ()

    @property
    def work_type(self) -> WorkType | None:
        return self.main.work_type if self.main else None

    @property
    def nothing_to_build(self) -> bool:
        return self.work_type in NOTHING_TO_BUILD


def _rule(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


_SYSTEM = (
    r"\b(?:systems?|solutions?|platforms?|portals?|erp|crm|hmis|applications?|apps?"
    r"|modules?|websites?)\b"
)
# First match wins: building words before product words, product words before the bare nouns.
_RULES: tuple[tuple[WorkType, re.Pattern[str]], ...] = (
    (
        WorkType.UPGRADE_EXISTING,
        _rule(r"\b(?:upgrad|enhanc|re-?engineer|redesign|revamp|moderni[sz])\w*"),
    ),
    (
        WorkType.NEW_BUILD,
        _rule(
            r"\bdesign(?:ing)?\s*(?:,|and|&)\s*(?:develop|build|implement|deliver|suppl)\w*"
            r"|,\s*design\s*,|\bdevelop(?:ment|ing)?\b|\bbuild(?:ing)?\s+(?:of\s+)?(?:an?|the)\b"
        ),
    ),
    (WorkType.CUSTOMISE_COTS, _rule(r"\bcustomi[sz]\w*")),
    (
        WorkType.IMPLEMENT_COTS,
        _rule(
            r"\b(?:implement|install|configur|commission|deploy|migrat)\w*\b"
            rf"(?=.*?{_SYSTEM})"
        ),
    ),
    (
        WorkType.HARDWARE_OR_SERVICE,
        _rule(
            r"\b(?:hosting|ssl|bulk\s+sms|sms\s+services?|hardware|computers?|laptops?"
            r"|desktops?|servers?|printers?|cabling|connectivity|internet|bandwidth"
            r"|cctv\s+cameras?)\b"
        ),
    ),
    (WorkType.LICENCES_ONLY, _rule(r"\blicen[cs]\w*|\bsubscriptions?\b|\brenewals?\b")),
    (
        WorkType.SUPPORT_MAINTENANCE,
        _rule(r"\b(?:support|maint(?:ain|enance)\w*|amc|help\s*desk)\b"),
    ),
    (WorkType.IMPLEMENT_COTS, _rule(_SYSTEM)),
    (WorkType.LICENCES_ONLY, _rule(r"\bsoftwares?\b")),
)
# In the tender's own terms of reference: software it asks the supplier to develop. Standard
# conditions say "design, development and implementation" of anything, so only the ToR is read.
_TOR_BUILD = _rule(
    r"\b(?:design(?:,|\s+and)?\s+)?develop(?:s|ing)?\s+(?:and\s+implement\s+)?"
    r"(?:an?\s+|the\s+)?(?:[\w-]+\s+){0,4}?"
    r"(?:system|portal|platform|application|app|website|module|gateway|api|dashboard|database)s?\b"
)


def line_type(text: str) -> tuple[WorkType, str] | None:
    """The work type one title or item asks for, with the words that say so."""
    for work_type, pattern in _RULES:
        match = pattern.search(text)
        if match:
            return work_type, match.group(0)
    return None


def decide_work_type(
    title: str, parts: Sequence[str] = (), passages: Iterable[Passage] = ()
) -> WorkTypeDecision:
    """`parts`: the tender's lots or items; `passages`: its documents (only the ToR is read)."""
    named = _system(title, title)
    listed = [s for s in (_system(p, p) for p in parts) if s is not None]
    asked = _tor_system(passages)
    systems = [s for s in (named, *listed, asked) if s is not None]
    main = named or _most_common(listed) or asked
    if main is None or main.work_type in NOTHING_TO_BUILD:
        buildable = [s for s in systems if s.work_type not in NOTHING_TO_BUILD]
        main = buildable[0] if buildable else main
    seen = {main.work_type} if main else set()
    others = []
    for system in systems:
        if system.work_type not in seen:
            seen.add(system.work_type)
            others.append(system)
    return WorkTypeDecision(main, tuple(others))


def _system(name: str, text: str) -> System | None:
    found = line_type(text)
    return System(name, *found) if found else None


def _most_common(systems: Sequence[System]) -> System | None:
    """The type most parts have; on a tie, the buildable one first (`WorkType` order)."""
    if not systems:
        return None
    counts = Counter(s.work_type for s in systems)
    order = list(WorkType)
    best = max(counts, key=lambda t: (counts[t], -order.index(t)))
    return next(s for s in systems if s.work_type is best)


def _tor_system(passages: Iterable[Passage]) -> System | None:
    for passage in passages:
        if passage.source is not SourceKind.TOR:
            continue
        match = _TOR_BUILD.search(passage.text)
        if match:
            quote = " ".join(match.group(0).split())
            return System(
                quote, WorkType.NEW_BUILD, quote, passage.source, passage.page
            )
    return None
