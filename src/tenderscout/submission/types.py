"""What is recorded about how a bid must be submitted (blueprint §8.3.4, §13.7)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from tenderscout.facts import SourceKind

CONFIRM_ON_EGP = "Confirm on e-GP"


class Channel(StrEnum):
    """`tender.submission_method`. MIXED: the parts have their own channels."""

    EGP = "EGP"
    PHYSICAL = "PHYSICAL"
    EMAIL = "EMAIL"
    MIXED = "MIXED"


@dataclass(frozen=True)
class Cited:
    """A value with the tender's own words and where they are."""

    value: str
    quote: str
    source: SourceKind
    page: int | None = None
    document_id: int | None = None

    def as_json(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "snippet": self.quote,
            "source": self.source.value,
            "page": self.page,
            "document_id": self.document_id,
        }


@dataclass(frozen=True)
class Part:
    """One part of the bid and its channel: the whole tender, or e.g. a hard copy."""

    channel: Channel
    what: str
    cite: Cited | None  # None: known from the portal only

    def as_json(self) -> dict[str, Any]:
        return {
            "channel": self.channel.value,
            "what": self.what,
            "cite": self.cite.as_json() if self.cite else None,
        }


@dataclass(frozen=True)
class EgpForm:
    """An online form of e-GP's pack, with the envelope e-GP files it under."""

    name: str | None  # None: the title could not be read
    envelope: str | None  # None: not known from the pack's folder
    document_id: int | None = None

    def as_json(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "envelope": self.envelope,
            "document_id": self.document_id,
        }


@dataclass(frozen=True)
class PortalInfo:
    """What the portals say: which one lists the tender, PPIP's `submission_methods` codes and
    `venue`."""

    portal: str | None = None
    methods: tuple[str, ...] = ()
    venue: str | None = None


@dataclass(frozen=True)
class Usual:
    """An entity's usual channel: `tenders` of its last `of` tenders used it."""

    channel: Channel
    tenders: int
    of: int


@dataclass
class Submission:
    channel: Channel | None = None
    parts: list[Part] = field(default_factory=list)
    venue: Cited | None = None
    opening_venue: Cited | None = None
    copies: Cited | None = None
    envelope_rules: list[Cited] = field(default_factory=list)
    label: Cited | None = None  # the label wording the documents ask for
    label_rules: list[Cited] = field(default_factory=list)
    soft_copy: Cited | None = None
    format_rules: list[Cited] = field(default_factory=list)
    email: Cited | None = None
    email_subject: Cited | None = None
    file_limit: Cited | None = None
    egp_forms: list[EgpForm] = field(default_factory=list)
    note: str | None = None  # why the channel is not simply the portal's
    warning: str | None = None  # the entity usually submits another way

    def egp_envelopes(self) -> dict[str, list[str]]:
        """Envelope → form names, in the pack's order, as e-GP shows them."""
        envelopes: dict[str, list[str]] = {}
        for form in self.egp_forms:
            names = envelopes.setdefault(form.envelope or CONFIRM_ON_EGP, [])
            names.append(form.name or CONFIRM_ON_EGP)
        return envelopes

    def as_json(self) -> dict[str, Any]:
        def one(cited: Cited | None) -> dict[str, Any] | None:
            return cited.as_json() if cited else None

        return {
            "decision": "submission",
            "channel": self.channel.value if self.channel else None,
            "parts": [part.as_json() for part in self.parts],
            "venue": one(self.venue),
            "opening_venue": one(self.opening_venue),
            "copies": one(self.copies),
            "envelope_rules": [rule.as_json() for rule in self.envelope_rules],
            "label": one(self.label),
            "label_rules": [rule.as_json() for rule in self.label_rules],
            "soft_copy": one(self.soft_copy),
            "format_rules": [rule.as_json() for rule in self.format_rules],
            "email": one(self.email),
            "email_subject": one(self.email_subject),
            "file_limit": one(self.file_limit),
            "egp_forms": [form.as_json() for form in self.egp_forms],
            "note": self.note,
            "warning": self.warning,
        }
