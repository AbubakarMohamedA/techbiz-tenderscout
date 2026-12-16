"""What a reader (portal adapter, extractor) says it saw: one value of one fact in one place."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from django.utils import timezone

from tenderscout.facts.sources import SourceKind

ALL_LOTS = "ALL"
CLOSING = "closing_at"


class State(StrEnum):
    """`tender_fact.state`."""

    STATED = "STATED"
    COMPUTED = "COMPUTED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NOT_STATED = "NOT_STATED"
    TEMPLATE_BLANK = "TEMPLATE_BLANK"
    DEFERRED_TO_CONTRACT = "DEFERRED_TO_CONTRACT"
    PORTAL_ONLY = "PORTAL_ONLY"  # the documents refer to the notice


WITH_VALUE = (State.STATED, State.COMPUTED)
ANSWERS = (*WITH_VALUE, State.NOT_APPLICABLE)  # the others are gaps

_TO_FILL_IN = re.compile(
    r"\[\s*(insert|specify|state|indicate|enter|select|fill)\b[^\]]*\]", re.IGNORECASE
)
_NOT_APPLICABLE = re.compile(r"n\W?a|(not )+app+lic\w*", re.IGNORECASE)
_LEFT_TO_CONTRACT = re.compile(
    r"(to be |as |will be )*"
    r"(per|prescribed|specified|provided|provisioned|stated|stipulated|agreed|indicated)"
    r"( in| under| by)? (the |a )?(signed |resulting |final )?contract\b.*",
    re.IGNORECASE,
)
_SEE_NOTICE = re.compile(
    r".*\b(in|on|per) the (tender |procurement )?(notice|portal|advertisement)",
    re.IGNORECASE,
)


def state_of(words: str) -> State:
    """What the tender's own words for a value are: a value, or the reason why there is none.
    Words with a number are always a value."""
    rest = " ".join(re.sub(r"[\W_]+", " ", _TO_FILL_IN.sub(" ", words)).split())
    if not rest:
        return State.TEMPLATE_BLANK
    if _NOT_APPLICABLE.fullmatch(rest):
        return State.NOT_APPLICABLE
    if not re.search(r"\d", rest):
        if _LEFT_TO_CONTRACT.fullmatch(rest):
            return State.DEFERRED_TO_CONTRACT
        if _SEE_NOTICE.fullmatch(rest):
            return State.PORTAL_ONLY
    return State.STATED


def is_date(key: str) -> bool:
    """Facts with such a name hold a date (2026-12-23) or a date and time, as ISO 8601."""
    return key.endswith(("_at", "_until", "_deadline", "_date"))


@dataclass(frozen=True)
class Quote:
    """The passage a value was read in. Workbooks have a sheet instead of a page."""

    document_id: int
    snippet: str
    page: int | None = None
    sheet: str | None = None

    def __post_init__(self) -> None:
        if not self.snippet.strip():
            raise ValueError("a quote needs the words it quotes")


@dataclass(frozen=True)
class Observation:
    """`words` are the tender's own words for the value. Give them whenever there are any: if
    they are no value ("[INSERT POINTS]", "N/A"), they count, and `value` is ignored. Without
    value and words the fact is NOT_STATED in that source. `rule` says how a date was computed.

    Only a portal notice needs no quote. Dates without a time zone are Kenyan time."""

    key: str
    source: SourceKind
    value: Any = None
    words: str | None = None
    quote: Quote | None = None
    lot_no: str = ALL_LOTS
    rule: str | None = None

    def __post_init__(self) -> None:
        if not self.key.strip() or not self.lot_no.strip():
            raise ValueError("an observation needs a key and a lot")
        if self.rule and self.value is None:
            raise ValueError(f"{self.key}: a rule without the value it gives")
        if (
            self.quote is None
            and self.source is not SourceKind.PORTAL_NOTICE
            and self.state is not State.NOT_STATED
        ):
            raise ValueError(f"{self.key}: a value from a document needs its quote")
        _ = self.stored_value  # raises for a date that is none

    @property
    def state(self) -> State:
        if self.words is not None:
            state = state_of(self.words)
            if state is State.NOT_APPLICABLE and self.key == CLOSING:
                return State.NOT_STATED  # every tender closes
            if state is not State.STATED:
                return state
        elif self.value is None:
            return State.NOT_STATED
        return State.COMPUTED if self.rule else State.STATED

    @property
    def stored_value(self) -> Any:
        """`tender_fact.value`. A computed value is kept together with its rule."""
        if self.state not in WITH_VALUE:
            return None
        value = (
            " ".join((self.words or "").split()) if self.value is None else self.value
        )
        if is_date(self.key):
            value = _iso(self.key, value)
        return {"value": value, "rule": self.rule} if self.rule else value


def _iso(key: str, value: Any) -> str:
    try:
        if len(value) == len("2026-12-23"):
            return dt.date.fromisoformat(value).isoformat()
        at = dt.datetime.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{key}: not a date as ISO 8601 text") from error
    zone = timezone.get_default_timezone()
    return (at if at.tzinfo else at.replace(tzinfo=zone)).astimezone(zone).isoformat()
