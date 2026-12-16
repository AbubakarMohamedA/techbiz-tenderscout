"""The method of a tender from its portal field and its documents' words (§9.7.2).

1. The portal's field is mapped with `config/methods.yaml`.
2. The documents can say more than the field; their strongest cue is taken (`cues`).
3. If they disagree, the documents win, and the note says so for the e-mail.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from django.conf import settings

from common.app_config_models import Method, MethodsConfig
from tenderscout.facts import precedence
from tenderscout.facts.sources import NAMES
from tenderscout.methods.cues import Cue, Passage, Tier, find_cues

type DecidedBy = Literal["FIELD", "DOCUMENTS"]


@dataclass(frozen=True)
class MethodDecision:
    code: str | None  # `tender.method_code`; None: not known
    by: DecidedBy | None
    field: str | None  # the portal's own words
    field_code: str | None
    cue: (
        Cue | None
    )  # the documents' words the code comes from, or that agree with the field
    note: str | None  # for the e-mail: why the label is not simply the portal's

    @property
    def method(self) -> Method | None:
        """The method's row of config/methods.yaml."""
        return _method(self.code) if self.code else None

    @property
    def label(self) -> str | None:
        """The short label of emails, Telegram topics and the Deadline Board (§9.7)."""
        return self.method.label if self.method else None

    @property
    def act_now(self) -> bool:
        """Marked ACT NOW on the Deadline Board (§14.7): single-source intent, EOI, BAFO."""
        return self.method is not None and self.method.act_now

    @property
    def invitation_only(self) -> bool:
        return self.method is not None and self.method.invitation_only


def identify(field: str | None, passages: Iterable[Passage]) -> MethodDecision:
    """`field`: the portal's procurement-method text, if any."""
    field = " ".join(field.split()) if field else None
    field_code = _methods().code_for(field) if field else None
    cue = _strongest(c for p in passages for c in find_cues(p))
    unknown = _unknown_field(field) if field and field_code is None else None
    if cue is not None and cue.code == field_code:
        return MethodDecision(field_code, "FIELD", field, field_code, cue, None)
    if cue is not None and (field_code is None or cue.tier < Tier.GENERIC):
        note = unknown + "." if unknown else _overruled(field, field_code, cue)
        return MethodDecision(cue.code, "DOCUMENTS", field, field_code, cue, note)
    if field_code is not None:
        return MethodDecision(field_code, "FIELD", field, field_code, None, None)
    note = f"{unknown}, and the documents do not name the method." if unknown else None
    return MethodDecision(None, None, field, None, None, note)


def _strongest(cues: Iterable[Cue]) -> Cue | None:
    def strength(cue: Cue) -> tuple[int, int, int, int]:
        return (cue.tier, precedence("method", cue.source), cue.order, cue.page or 0)

    return min(cues, key=strength, default=None)


def _unknown_field(field: str) -> str:
    return f'The portal gives the method as "{field}", which config/methods.yaml does not map'


def _overruled(field: str | None, field_code: str | None, cue: Cue) -> str | None:
    if field is None or field_code is None:
        return None
    place = NAMES[cue.source] + (f", page {cue.page}" if cue.page else "")
    return (
        f'The portal gives the method as "{field}" ({_method(field_code).label}), but the'
        f' {place} says "{cue.quote}": {_method(cue.code).label}. The documents win.'
    )


def _methods() -> MethodsConfig:
    methods: MethodsConfig = settings.TENDERSCOUT_CONFIG.methods
    return methods


def _method(code: str) -> Method:
    return _methods().methods[code]
