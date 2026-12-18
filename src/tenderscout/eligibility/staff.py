"""A key-staff requirement against the role profiles (§11.1, §12.3).

The extractor gives the years and the number of people as values. The role, the degree and the
certificates are in the requirement's words, and are read from them here by rules.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from tenderscout.compliance import (
    Criterion,
    Degree,
    Fit,
    Gap,
    KeyStaffNeed,
    match_key_staff,
)
from tenderscout.compliance.staff_roles import jobs_in, only_job_in
from tenderscout.db.models import StaffProfile
from tenderscout.eligibility.outcome import Outcome, Status, to_prepare, unknown
from tenderscout.eligibility.register import Asks

# "Masters an advantage" asks for nothing: the clause goes.
_NOT_ASKED = re.compile(
    r"[^,;.()]*\b(advantage|added value|preferred|preferably|desirable)\b[^,;.()]*",
    re.IGNORECASE,
)
_CERTIFICATE = re.compile(
    r"\b(PMP|PRINCE ?2|TOGAF|CISSP|CISM|CISA|CEH|ISTQB|CKAD?|ITIL|CSM|OSCP)\b",
    re.IGNORECASE,
)
_CERTIFIED = re.compile(
    r"\bcertifications?\b|\bcertified\b|\bprofessional (qualification|certificate)",
    re.IGNORECASE,
)
_ALL_OF = re.compile(r"\band\b|;", re.IGNORECASE)
_DEGREES = (  # the lowest that is named is enough
    (Degree.DIPLOMA, re.compile(r"\bdiploma\b", re.IGNORECASE)),
    (
        Degree.BACHELORS,
        re.compile(r"\bbachelor|\bB\.?Sc\b|\bundergraduate\b", re.IGNORECASE),
    ),
    (
        Degree.MASTERS,
        re.compile(r"\bmaster'?s\b|\bM\.?Sc\b|\badvanced degree\b", re.IGNORECASE),
    ),
    (Degree.PHD, re.compile(r"\bPh\.?D\b|\bdoctorate\b", re.IGNORECASE)),
)
_ANY_DEGREE = re.compile(r"\bdegree\b", re.IGNORECASE)
_BEFORE_THE_ROLE = re.compile(
    r"^\W*((copies|copy|CVs?|curriculum vitae|certificates?|of|for|and|the|an?|at least"
    r"|one|\(?\d+\)?|qualified)\W+)+",
    re.IGNORECASE,
)
_AFTER_THE_ROLE = re.compile(
    r"[:,;(]|\b(shall|should|must|with|having|who|holding|possess\w*|is|to)\b",
    re.IGNORECASE,
)
_PAPERS = re.compile(r"\bCVs?\b|\bcurriculum vitae\b|\bcertificates\b", re.IGNORECASE)
_NOT_CHECKED = "The subject of the degree and the years in the field are not checked."


def match_staff(asks: Asks) -> Outcome:
    text = _NOT_ASKED.sub(" ", asks.text)
    role = role_of(text)
    if role is None:
        if _PAPERS.search(text) and not _asks_of_people(text, asks):
            return to_prepare("Key staff papers: attach them when preparing the bid.")
        return unknown("Key staff: the bot cannot tell which role is asked for.")
    if not StaffProfile.objects.filter(active=True).exists():
        text = f"{role}: there are no staff profiles yet (/staff)."
        return Outcome(Status.UNKNOWN, text, unanswered=True)
    need = _need(role, text, asks)
    [found] = match_key_staff([need])
    if found.met:
        codes = ", ".join(found.suitable)
        return Outcome(Status.MET, f"{role}: {codes}. {_NOT_CHECKED}")
    return _short(need, found.fits, doubtful="min_years" in asks.unconfirmed)


@dataclass(frozen=True)
class MostYears:
    """The profile in a role with the most years; None: nobody has recorded them."""

    years: int | None
    text: str


def most_years(asks: Asks) -> MostYears | None:
    """For a tender that gives points by the years of one person. None: the words do not name one
    role, or ask for several people."""
    role = role_of(_NOT_ASKED.sub(" ", asks.text))
    if role is None or (asks.largest("count", "quantity") or 1) > 1:
        return None
    if not StaffProfile.objects.filter(active=True).exists():
        return MostYears(None, f"{role}: there are no staff profiles yet (/staff).")
    [found] = match_key_staff([KeyStaffNeed(role=role)])
    codes = [fit.code for fit in found.fits]
    if not codes:
        return MostYears(0, f"{role}: no profile in that role.")
    rows = StaffProfile.objects.filter(code__in=codes, years_experience__isnull=False)
    # The years are encrypted: they are compared here, not in SQL.
    best = min(rows, key=lambda row: (-row.years_experience, row.code), default=None)
    if best is None:
        return MostYears(
            None, f"{role}: the years of {', '.join(codes)} are not recorded."
        )
    return MostYears(best.years_experience, f"{role}: {best.code}. {_NOT_CHECKED}")


def states_a_threshold(asks: Asks) -> bool:
    """A degree, years or a certificate, and not only a role. Not when it also asks for a
    certification that the rules cannot name: nobody has checked that one."""
    text = _NOT_ASKED.sub(" ", asks.text)
    if _CERTIFIED.search(text) and not _certificates(text):
        return False
    years = asks.largest("min_years") is not None
    return years or bool(_degree(text) or _certificates(text))


def role_of(text: str) -> str | None:
    """The role asked for, if the words name one job. "Project Manager and Architect" may be one
    person or two, so it is left to a person."""
    start = _BEFORE_THE_ROLE.sub("", text)
    head = _AFTER_THE_ROLE.split(start, maxsplit=1)[0].strip()
    jobs = jobs_in(head)
    if len(jobs) > 1 and re.search(r"\band\b|&", head, re.IGNORECASE):
        return None
    return head if jobs else only_job_in(text)


def _asks_of_people(text: str, asks: Asks) -> bool:
    """More than papers: a job, a degree, years or a certificate."""
    asked = jobs_in(text) or _degree(text) or _certificates(text)
    return bool(asked) or asks.largest("min_years") is not None


def _need(role: str, text: str, asks: Asks) -> KeyStaffNeed:
    years, count = asks.largest("min_years"), asks.largest("count", "quantity")
    return KeyStaffNeed(
        role=role,
        degree=_degree(text),
        min_years=int(years) if years else None,
        certificates=_certificates(text),
        count=max(int(count or 1), 1),
    )


def _degree(text: str) -> Degree | None:
    for degree, pattern in _DEGREES:
        if pattern.search(text):
            return degree
    return Degree.BACHELORS if _ANY_DEGREE.search(text) else None


def _certificates(text: str) -> tuple[tuple[str, ...], ...]:
    """ "PMP or PRINCE2 and TOGAF": one of the first two, and the third."""
    groups: list[list[str]] = []
    end = 0
    for found in _CERTIFICATE.finditer(text):
        if not groups or _ALL_OF.search(text[end : found.start()]):
            groups.append([])
        groups[-1].append(found[1].upper().replace(" ", ""))
        end = found.end()
    return tuple(tuple(dict.fromkeys(group)) for group in groups)


def _short(need: KeyStaffNeed, fits: tuple[Fit, ...], *, doubtful: bool) -> Outcome:
    """Not enough suitable profiles. Who could still fill the place decides how bad it is."""
    levels = [_level(fit, doubtful=doubtful) for fit in fits]
    lacking = [f"{f.code} ({', '.join(map(_gap, f.gaps))})" for f in fits if f.gaps]
    text = f"{need.role}: {need.count} asked. "
    text += f"Short: {'; '.join(lacking)}." if lacking else "No profile in that role."
    if sum(level <= 1 for level in levels) >= need.count:
        return Outcome(Status.PARTIAL, text)
    if sum(level <= 2 for level in levels) >= need.count:  # noqa: PLR2004 - see _level
        return unknown(text)
    return Outcome(Status.NOT_MET, text, hard=True)


def _level(fit: Fit, *, doubtful: bool) -> int:
    """0: suitable. 1: only not available now. 2: something is not recorded, or the tender's
    years are in doubt. 3: does not fit."""
    level = 0
    for gap in fit.gaps:
        if gap.has is None or (doubtful and gap.criterion is Criterion.YEARS):
            level = max(level, 2)
        else:
            level = max(level, 1 if gap.criterion is Criterion.AVAILABLE else 3)
    return level


def _gap(gap: Gap) -> str:
    if gap.criterion is Criterion.AVAILABLE:
        return "not available" if gap.has else "availability not recorded"
    has = gap.has or "not recorded"
    return f"{gap.criterion.value.lower()}: {gap.asked} asked, {has}"
