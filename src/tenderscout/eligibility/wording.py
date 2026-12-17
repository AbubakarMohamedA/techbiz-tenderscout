"""What a scoring criterion is about, and the figures it states, read from its words (§11.9.1).

Rules only. They were made from the criteria of the build tenders' workbooks (tests/golden/split.json).
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any

from tenderscout.eligibility.bands import COUNTED
from tenderscout.extract.numbers import numbers_in


class Topic(StrEnum):
    JUDGED = "JUDGED"  # evaluators judge how well it is written or shown
    PRODUCT = "PRODUCT"  # what the system does
    STAFF = "STAFF"
    PROJECTS = "PROJECTS"  # what the firm has done before
    OTHER = "OTHER"  # papers and figures, or not known


_BY_TYPE = {
    "KEY_STAFF": Topic.STAFF,
    "SIMILAR_PROJECTS": Topic.PROJECTS,
    "CLIENT_REFERENCES": Topic.PROJECTS,
    "METHODOLOGY_WORKPLAN": Topic.JUDGED,
    "DEMO_PRESENTATION": Topic.JUDGED,
    "TRAINING": Topic.JUDGED,
    "SUPPORT_SLA": Topic.JUDGED,
    "DATA_MIGRATION": Topic.JUDGED,
    "FUNCTIONAL_REQUIREMENT": Topic.PRODUCT,
    "NON_FUNCTIONAL_REQUIREMENT": Topic.PRODUCT,
    "TECH_SPEC_COMPLIANCE": Topic.PRODUCT,
    "HARDWARE_SPEC": Topic.PRODUCT,
}
_EXPERIENCE = re.compile(r"\bexperience\b", re.IGNORECASE)
# The words that come first in a criterion are its heading, so they decide.
_BY_WORDS = {
    topic: re.compile(pattern, re.IGNORECASE)
    for topic, pattern in {
        Topic.JUDGED: r"\b(methodolog(y|ies)|approach|understanding|work ?plan|project plan"
        r"|(implementation|migration|test|training|delivery|rollout|support)[\w -]{0,20} plan"
        r"|plan and schedule|presentation|demo|demonstration|proof of concept|training"
        r"|knowledge transfer|capacity[- ]building|risk management|strategy|support,? (and )?SLA"
        r"|support and maintenance|SLA|architecture|design)\b",
        Topic.PRODUCT: r"\b(functional requirements?|technical (requirements?|specifications?)"
        r"|(system|solution|core)[\w -]{0,20} (features?|capabilit(y|ies)))\b",
        Topic.STAFF: r"\b(key (experts?|personnel|staff)|personnels?|staff|experts?|CVs?"
        r"|curriculum vitae|(team|project|test|QA) lead(er)?|project manager|architect"
        r"|developers?|engineer|specialist|analyst|designer)\b",
        Topic.PROJECTS: r"\b(similar (\w+ ){0,3}(projects?|assignments?|works|contracts?"
        r"|implementations?|services)|projects|assignments|track record"
        r"|(customer|client) references?|(reference|recommendation) letters?)\b",
        Topic.OTHER: r"\b(certificat\w+|certified|accredit\w+|registration|turnover|audited"
        r"|financial|licen[cs]es?|permit|credit|partnership)\b",
    }.items()
}
_NUMBER = (
    r"(?:\b[a-z]+ ?\(\d+\)|\b\d+\b|\b(?:one|two|three|four|five|six|seven|eight|nine|ten"
    r"|eleven|twelve)\b)"
)
_WITHIN = re.compile(rf"\b(?:last|past|previous)\s+({_NUMBER})\s+years?\b", re.I)
_COUNT = re.compile(
    rf"({_NUMBER})\s+(?!(?:marks?|mks?|points?|years?|yrs?|months?|days?)\b)"
    rf"(?:[\w/-]+\s+){{0,3}}?{COUNTED}\b",
    re.I,
)
_YEARS = re.compile(
    rf"({_NUMBER})\s*(?:\+|or more)?\s*(?:consecutive\s+)?(?:years?|yrs?)\b", re.I
)
_KES = re.compile(
    r"\b(?:KES|Kshs?)\b\.?\s*(\d[\d,]*(?:\.\d+)?(?:\s*(?:million|billion|bn|m)\b)?)",
    re.I,
)
_TOGETHER = re.compile(r"\bcumm?ulat", re.I)  # the projects may add up to the value


def topic_of(text: str, requirement_type: str | None = None) -> Topic:
    if known := _BY_TYPE.get(requirement_type or ""):
        return known
    first = {t: m.start() for t, p in _BY_WORDS.items() if (m := p.search(text))}
    if experience := _EXPERIENCE.search(text):
        if all(experience.start() < start for start in first.values()):
            # "Experience of staff" is about staff, "experience in software" about the firm.
            people = Topic.STAFF in first and Topic.PROJECTS not in first
            return Topic.STAFF if people else Topic.PROJECTS
    return min(first, key=lambda topic: first[topic], default=Topic.OTHER)


def stated_in(text: str, topic: Topic) -> dict[str, Any]:
    """The figures of a criterion that has no requirement of its own, under the names the
    extractor uses (`requirement.normalised`)."""
    found: dict[str, Any] = {}
    if within := _first(_WITHIN, text):
        found["within_years"] = within
    if topic is Topic.PROJECTS and (count := _first(_COUNT, text)):
        found["count"] = count
    if topic is Topic.STAFF:
        rest = _WITHIN.sub(" ", text)
        years = [n for m in _YEARS.finditer(rest) if (n := _value(m[1]))]
        if years:
            found["min_years"] = max(years)
    if not _TOGETHER.search(text) and (value := _first(_KES, text)):
        found["min_value_kes"] = value
    return found


def _first(pattern: re.Pattern[str], text: str) -> float | None:
    match = pattern.search(text)
    return _value(match[1]) if match else None


def _value(words: str) -> float | None:
    """ "five (5)" is 5; words that name two numbers are no value."""
    numbers = numbers_in(words)
    return numbers.pop() if len(numbers) == 1 else None
