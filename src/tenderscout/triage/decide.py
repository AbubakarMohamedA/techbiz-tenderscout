"""The triage of one tender (blueprint §9.3.1): its work type, whether it goes to the short digest
instead of the main queue, and why.

A tender goes to the digest, with no draft, when it has nothing to build (licences, support,
hardware or a service) or when its method leaves nothing to bid for (direct procurement, the
`LOG_ONLY` methods of config/methods.yaml). It stays searchable: nothing is deleted or hidden.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from django.conf import settings

from common.app_config_models import Method
from tenderscout.methods import Passage
from tenderscout.triage.method_note import Note, method_note
from tenderscout.triage.reserved import RequirementLine, Reservation, reservation
from tenderscout.triage.supplier import named_supplier
from tenderscout.triage.worktype import WorkTypeDecision, decide_work_type

LOCKED = "LOG_ONLY"  # config/methods.yaml handling: no alert, no draft


@dataclass(frozen=True)
class TriageInput:
    title: str
    method_code: str | None = None  # `tender.method_code` (FR-021)
    parts: Sequence[str] = ()  # lot or item titles
    passages: Sequence[Passage] = ()
    requirements: Sequence[RequirementLine] = ()
    agpo_field: bool | None = None  # the portal's reservation field
    agpo_field_group: str | None = None
    # The portal's category is not used: T21 is Goods and buildable.
    category: str | None = None


@dataclass(frozen=True)
class Triage:
    work: WorkTypeDecision
    method_code: str | None
    named_supplier: str | None = None
    reservation: Reservation | None = None
    notes: tuple[Note, ...] = ()

    @property
    def nothing_to_build(self) -> bool:
        return self.work.nothing_to_build

    @property
    def locked(self) -> bool:
        """The method leaves nothing to bid for."""
        method = _method(self.method_code)
        return method is not None and method.handling == LOCKED

    @property
    def to_digest(self) -> bool:
        return self.nothing_to_build or self.locked

    @property
    def needs_draft(self) -> bool:
        return not self.to_digest

    @property
    def reason(self) -> str | None:
        """The digest's line: why the tender is out of the main queue. None if it is not."""
        method = _method(self.method_code)
        if self.locked and method is not None:
            supplier = f" from {self.named_supplier}" if self.named_supplier else ""
            return f"{method.name}{supplier}: nothing to bid."
        main = self.work.main
        if self.nothing_to_build and main is not None:
            return f'Nothing to build: {main.work_type.words} ("{main.quote}").'
        return None


def triage(given: TriageInput) -> Triage:
    work = decide_work_type(given.title, given.parts, given.passages)
    method = _method(given.method_code)
    locked = method is not None and method.handling == LOCKED
    note = method_note(given.passages)
    return Triage(
        work=work,
        method_code=given.method_code,
        named_supplier=named_supplier(given.passages) if locked else None,
        reservation=reservation(
            given.agpo_field, given.agpo_field_group, given.requirements
        ),
        notes=(note,) if note else (),
    )


def _method(code: str | None) -> Method | None:
    if code is None:
        return None
    method: Method | None = settings.TENDERSCOUT_CONFIG.methods.methods.get(code)
    return method
