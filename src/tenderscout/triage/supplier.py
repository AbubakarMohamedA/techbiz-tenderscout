"""The supplier a direct procurement names (blueprint §9.7.1 row 10, §9.3.1).

Read in the places that say who gets the contract: the terms of reference, the tender data sheet,
the special conditions, the invitation and addenda. The first name given with words that tie it to
the contract ("from the developer and IPR holder, X Ltd", "direct procurement from M/s X Limited")
wins; otherwise the company the terms of reference name most often.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable

from tenderscout.facts import SourceKind
from tenderscout.methods import Passage

_READ = {
    SourceKind.TOR,
    SourceKind.TDS,
    SourceKind.SCC,
    SourceKind.INVITATION,
    SourceKind.ADDENDUM,
    SourceKind.PORTAL_NOTICE,
}
# A company: capitalised words (a bracketed place may follow one), ending in its legal form.
_COMPANY = (
    r"(?P<name>[A-Z][\w&'.-]*(?:\s+(?:\([A-Z][\w ]*\)|[A-Z][\w&'.-]*|of|and|&)){0,8}?"
    r"\s+(?:Co\.?,?\s+)?(?:Ltd\.?|Limited|Inc\.?|PLC|LLC|LLP|Corporation|GmbH|S\.?A\.?))"
)
_TIED = re.compile(
    r"(?i:\bfrom\s+(?:the\s+)?(?:original\s+|existing\s+|incumbent\s+)?"
    r"(?:developer|vendor|manufacturer|oem|ipr\s+holder|supplier|contractor)"
    r"(?:\s+and\s+(?:ipr\s+holder|developer|owner))?\s*,?\s*"
    r"|\bdirect(?:ly)?\s+(?:procurement\s+)?from\s+|\bawarded\s+to\s+"
    r"|\bthe\s+service\s+provider\s+is\b[\s_]*)"
    r"(?:(?i:m/s\.?|messrs\.?)\s+)?" + _COMPANY
)
_ANY = re.compile(_COMPANY)


def named_supplier(passages: Iterable[Passage]) -> str | None:
    read = [p for p in passages if p.source in _READ]
    for passage in read:
        match = _TIED.search(passage.text)
        if match:
            return _clean(match["name"])
    counts = Counter(
        _clean(m["name"])
        for p in read
        if p.source is SourceKind.TOR
        for m in _ANY.finditer(p.text)
    )
    return counts.most_common(1)[0][0] if counts else None


def _clean(name: str) -> str:
    return " ".join(name.split()).rstrip(".")
