"""The words of `/staff`: which role profile, and what changes in it (§12.3, §14.3).

`<CODE> ["role"] [degree] [years] [CERTIFICATE=true|false|unknown] [available=true|false]
[active=true|false]`, in any order after the code. Anything that is not clear raises NotClear.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum

from tenderscout.compliance.command import NotClear, refuse_private, straight_quotes

MAX_ROLE = 60
MAX_CERTIFICATE = 40
MAX_YEARS = 60

_CODE = re.compile(r"[A-Z]{2,8}-\d{1,2}")
_PART = re.compile(r'"(?P<quoted>[^"]*)"(?P<answer>=\S*)?|(?P<word>[^\s"]+)')
# A role says a job. This keeps out a person's name typed in its place.
_JOB = re.compile(
    r"\b(manager|lead|leader|head|director|coordinator|officer|architect|developer|programmer"
    r"|engineer|designer|analyst|tester|administrator|specialist|expert|consultant|advisor"
    r"|adviser|accountant|auditor|trainer|technician|writer|scientist|master|owner)\b",
    re.IGNORECASE,
)
_VALUES = {"true": True, "false": False, "unknown": None}


class Degree(StrEnum):
    """The highest degree, lowest first."""

    NONE = "none"
    DIPLOMA = "diploma"
    BACHELORS = "bachelors"
    MASTERS = "masters"
    PHD = "phd"


_DEGREES = {degree.value: degree for degree in Degree} | {
    "bachelor": Degree.BACHELORS,
    "master": Degree.MASTERS,
    "doctorate": Degree.PHD,
}


@dataclass
class Change:
    """What was typed. None, or a certificate that is not there: it stays as it is."""

    role: str | None = None
    degree: Degree | None = None
    years: int | None = None
    available: bool | None = None
    active: bool | None = None
    # By name_key: the name as typed, and the answer (None: take it out of the profile).
    certificates: dict[str, tuple[str, bool | None]] = field(default_factory=dict)


def name_key(certificate: str) -> str:
    """The same for `PRINCE2`, `Prince 2` and `PRINCE_2`."""
    return re.sub(r"[\W_]", "", certificate).casefold()


def split_code(arguments: str) -> tuple[str, str]:
    """The profile's code, and the rest of the line."""
    code, *rest = arguments.split(maxsplit=1)
    if not _CODE.fullmatch(code.upper()):
        raise NotClear("Start with the code of the profile, like PM-1.")
    return code.upper(), "".join(rest).strip()


def parse_change(rest: str) -> Change:
    change = Change()
    for part in _PART.finditer(straight_quotes(rest)):
        quoted, word = part["quoted"], part["word"]
        if quoted is None:
            name, is_answer, value = word.partition("=")
            if is_answer:
                _answer(change, name, value)
            else:
                _degree_or_years(change, word)
        elif part["answer"]:
            _answer(change, " ".join(quoted.split()), part["answer"][1:])
        else:
            _role(change, " ".join(quoted.split()))
    return change


def _role(change: Change, role: str) -> None:
    if change.role is not None:
        raise NotClear("Give one role.")
    if len(role) > MAX_ROLE:
        raise NotClear(f"A role can have {MAX_ROLE} characters at most.")
    refuse_private(role)
    if not _JOB.search(role):
        raise NotClear('A role says the job, like "Project Manager": never a name.')
    change.role = role


def _degree_or_years(change: Change, word: str) -> None:
    degree = _DEGREES.get(re.sub("['’]", "", word).lower())
    if degree is not None:
        if change.degree is not None:
            raise NotClear("Give one degree.")
        change.degree = degree
    elif re.fullmatch(r"[0-9]+", word):
        if change.years is not None:
            raise NotClear("Give one number of years.")
        if len(word) > len(str(MAX_YEARS)) or int(word) > MAX_YEARS:
            raise NotClear(f"Experience is {MAX_YEARS} years at most.")
        change.years = int(word)
    else:
        raise NotClear(
            f"I do not understand {word}. A degree is one of: {', '.join(Degree)}."
        )


def _answer(change: Change, name: str, typed: str) -> None:
    value = typed.lower()
    key = name_key(name)
    if key in {"available", "active"}:
        if _VALUES.get(value) is None:
            raise NotClear(f"{key} needs true or false.")
        if getattr(change, key) is not None:
            raise NotClear(f"{key} is there twice.")
        setattr(change, key, _VALUES[value])
        return
    if not key or len(name) > MAX_CERTIFICATE:
        raise NotClear(
            f"A certification needs a name of {MAX_CERTIFICATE} characters at most."
        )
    refuse_private(name)
    if value not in _VALUES:
        raise NotClear(f"{name} needs true, false or unknown.")
    if key in change.certificates:
        raise NotClear(f"{name} is there twice.")
    change.certificates[key] = (name, _VALUES[value])
