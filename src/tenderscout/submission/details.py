"""The details of a physical or email submission (§8.3.4, §13.7 B and C), each cited."""

from __future__ import annotations

import re

from tenderscout.facts import SourceKind
from tenderscout.submission import rules as r
from tenderscout.submission.sentences import (
    Sentence,
    every,
    first_cite,
    first_value,
)
from tenderscout.submission.types import Cited, PortalInfo, Submission

_VENUE_MAX = 160
_PPIP_ONLINE = {"", "ONLINE", "N/A", "NA", "NONE", "NOT APPLICABLE"}


def physical(found: Submission, sentences: list[Sentence], portal: PortalInfo) -> None:
    found.venue = _venue(sentences) or _ppip_venue(portal)
    found.opening_venue = first_value(sentences, r.OPENING, _opening)
    found.copies = _copies(sentences)
    found.envelope_rules = every(sentences, r.ENVELOPES)
    found.label = first_value(sentences, r.DO_NOT_OPEN, _do_not_open)
    found.label_rules = every(sentences, r.LABELLING)
    soft = (s for s in sentences if not r.NEGATED.search(s.text))
    found.soft_copy = first_cite(soft, r.SOFT_COPY)
    found.format_rules = every(sentences, r.FORMAT)


def email(found: Submission, sentences: list[Sentence]) -> None:
    bids = [s for s in sentences if r.EMAIL.search(s.text)]
    found.email = first_value(bids, r.ADDRESS, lambda m: m.group(0).rstrip("."))
    found.email_subject = first_value(sentences, r.SUBJECT, lambda m: m["v"].strip())


def file_limit(sentences: list[Sentence]) -> Cited | None:
    return first_value(sentences, r.FILE_LIMIT, _size)


def _venue(sentences: list[Sentence]) -> Cited | None:
    for pattern in r.VENUES:
        for sentence in sentences:
            match = pattern.search(sentence.text)
            if match and (value := _venue_value(match)) and r.PLACE.search(value):
                return sentence.cite(value)
    return None


def _venue_value(match: re.Match[str]) -> str:
    value = r.NEXT_CLAUSE.split(_trimmed(match), maxsplit=1)[0]
    if len(value) > _VENUE_MAX:
        value = value[:_VENUE_MAX].rsplit(" ", 1)[0]
    return r.DANGLING_LABEL.sub("", value)


def _ppip_venue(portal: PortalInfo) -> Cited | None:
    """PPIP's `venue` field, unless it says the tender is online."""
    venue = " ".join((portal.venue or "").split())
    if venue.upper() in _PPIP_ONLINE:
        return None
    return Cited(venue, venue, SourceKind.PORTAL_NOTICE)


def _copies(sentences: list[Sentence]) -> Cited | None:
    """The count, e.g. "1 original + 2 copies", from a sentence that gives one."""
    for sentence in sentences:
        text = sentence.text
        if not r.COUNTED.search(text) or r.NOT_APPLICABLE.search(text):
            continue
        originals, copies = r.ORIGINALS.search(text), r.COPIES.search(text)
        if originals is None and copies is None:
            continue
        n = _count(originals["n"]) if originals else 1
        value = f"{n} original" + ("s" if n > 1 else "")
        if copies:
            c = _count(copies["n"])
            value += f" + {c} cop" + ("y" if c == 1 else "ies")
        return sentence.cite(value)
    return None


def _count(word: str) -> int:
    return int(word) if word.isdigit() else r.NUMBER_WORDS[word.lower()]


def _trimmed(match: re.Match[str]) -> str:
    value = match["v"]
    tail = r.TAIL.search(value)
    if tail:
        value = value[: tail.start()]
    return value.strip(" .,;:")


def _opening(match: re.Match[str]) -> str | None:
    value = r.OPENING_TAIL.split(match["v"], maxsplit=1)[0].strip(" .,;:")
    return value if r.OPENING_PLACE.search(value) else None


def _do_not_open(match: re.Match[str]) -> str:
    return f"DO NOT OPEN BEFORE {match['v'].strip(' ,;:’')}".strip()


def _size(match: re.Match[str]) -> str:
    unit = match["u"].upper()
    return f"{match['v']} {'MB' if unit.startswith('MEGA') else unit}"
