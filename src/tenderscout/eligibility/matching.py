"""One requirement of a tender against everything recorded about us (§11.1). Rules, no Claude."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import cache

from tenderscout.catalogue.definitions import definitions
from tenderscout.catalogue.matching import match, ruled_out
from tenderscout.catalogue.store import add_to_register
from tenderscout.checklists.asked import SAME_ITEM
from tenderscout.compliance.command import is_key
from tenderscout.db.models import CatalogueItem, ComplianceItem, Requirement
from tenderscout.eligibility.outcome import (
    Days,
    Outcome,
    Status,
    to_prepare,
    unknown,
    worst,
)
from tenderscout.eligibility.projects import match_projects
from tenderscout.eligibility.register import AGPO, Asks, hold_against, reserved
from tenderscout.eligibility.staff import match_staff

SIMILAR_PROJECTS = "SIMILAR_PROJECTS_COMPLETED"
SECURITY = "TENDER_SECURITY"
# About the product: held against our capabilities by FR-051, so nothing is claimed here.
_PRODUCT = frozenset(
    """FUNCTIONAL_REQUIREMENT NON_FUNCTIONAL_REQUIREMENT TECH_SPEC_COMPLIANCE HARDWARE_SPEC
    SOFTWARE_LIST_IP PRODUCT_LITERATURE DATA_MIGRATION WORK_SAMPLES DEMO_PRESENTATION""".split()
)
_OTHERWISE = "OTHER_"
# Rules about how to tender, which have no type of their own (§10.3). Anything else without a type
# is for a person to read.
_RULES = re.compile(
    r"\b(only|more than) one (tender|proposal|bid)|\bmultiple (tenders|proposals|bids)\b"
    r"|\b(late|after the (\w+ )?deadline)\b.{0,60}\breject|\bno later than the deadline"
    r"|\balternative (tenders?|proposals?|bids?)\b"
    r"|\bjoint ventures? (are |is )?not (applicable|allowed|permitted)"
    r"|\bseparate envelopes?\b|\bsealed (financial )?(proposal|envelope)"
    r"|\b(be|written|submitted) in english\b|\benglish language\b"
    r"|\bmust not include (any )?(financial|price)|\bwithout alterations?\b"
    r"|\bcommissions?, gratuities|\bone (tender|proposal|bid) per\b",
    re.IGNORECASE,
)
# Rules that open with who they are for, and it is not us: one Kenyan firm, tendering alone.
_NOT_FOR_US = re.compile(
    r"^\W*(in (the )?case of )?(an? )?("
    r"(state|government)[- ]owned (enterprise|entit|institution)"
    r"|foreign (tenderer|bidder|firm|compan)"
    r"|(JVs?|joint ventures?)\b(?! (are |is )?not (applicable|allowed|permitted)))",
    re.IGNORECASE,
)
_IF_APPLICABLE = re.compile(
    r"\b(if|where|when) applicable\b|\bif any\b|\boptional\b", re.IGNORECASE
)


@dataclass
class Recorded:
    """What one tender is held against; the register and the lead times are read once."""

    days: Days
    reserved_group: str | None
    register: dict[str, ComplianceItem] = field(default_factory=dict)
    lead_times: dict[str, str | None] = field(default_factory=lambda: _lead_times())

    def row(self, key: str) -> ComplianceItem:
        """An item nobody has asked about before becomes an open question (§15.10.2)."""
        if key not in self.register:
            add_to_register({key})
            self.register[key] = ComplianceItem.objects.get(pk=key)
        return self.register[key]

    def reservation(self) -> Outcome | None:
        if not self.reserved_group:
            return None
        lead_time = self.lead_times.get(AGPO)
        return reserved(self.reserved_group, self.row(AGPO), self.days, lead_time)


@dataclass(frozen=True)
class Matched:
    requirement: Requirement
    outcome: Outcome
    similar_projects: bool = False


def match_requirement(requirement: Requirement, recorded: Recorded) -> Matched:
    kind, text = requirement.requirement_type, requirement.text
    asks = Asks.of(text, requirement.normalised)
    if _NOT_FOR_US.search(text):
        said = "Only for joint ventures, foreign or state-owned tenderers."
        return Matched(requirement, Outcome(Status.NOT_APPLICABLE, said))
    keys, recognised = match(kind, text)
    if kind == "KEY_STAFF":
        return Matched(requirement, match_staff(asks))
    if keys and all(is_key(key) for key in keys):
        wanted = {SAME_ITEM.get(key, key) for key in keys}
        outcome = worst(_items(wanted, asks, recorded))
        return Matched(requirement, outcome, SIMILAR_PROJECTS in wanted)
    if ruled_out(kind, text):
        said = "The tender says that this is not required."
        return Matched(requirement, Outcome(Status.NOT_APPLICABLE, said))
    return Matched(requirement, _without_item(kind, text, recognised and not keys))


def _without_item(kind: str | None, text: str, known_type: bool) -> Outcome:
    if kind in _PRODUCT:
        return unknown("Not compared with what our systems do.")
    if known_type:
        return to_prepare("To prepare with the bid, as the tender says.")
    if kind is None or kind.startswith(_OTHERWISE):
        if _RULES.search(text):
            return to_prepare("A rule of this tender: follow it when preparing.")
    return unknown("The bot does not know this requirement: read it.")


def _items(keys: set[str], asks: Asks, recorded: Recorded) -> list[Outcome]:
    places = {key: _answered_by().get(key, ("REGISTER", key)) for key in sorted(keys)}
    found = []
    if any(place == "STAFF" for place, _ in places.values()):
        found.append(match_staff(asks))
    if any(place == "PORTFOLIO" for place, _ in places.values()):
        found.append(
            match_projects(
                asks,
                recorded.days,
                reference="CLIENT_REFERENCES" in keys,
                certificate="COMPLETION_CERTIFICATES" in keys,
            )
        )
    for key, (place, register_key) in places.items():
        if place == "PER_BID":
            found.append(to_prepare("A form to prepare and sign for this bid."))
        elif key == SECURITY:
            found.append(_security(asks))
        elif place == "REGISTER":
            found.append(_register_item(key, register_key or key, asks, recorded))
    return found


def _register_item(
    key: str, register_key: str, asks: Asks, recorded: Recorded
) -> Outcome:
    if key == AGPO:
        if reservation := recorded.reservation():
            return reservation
        if _IF_APPLICABLE.search(asks.text):
            said = "Only for AGPO groups, and the tender is not reserved."
            return Outcome(Status.NOT_APPLICABLE, said)
    row = recorded.row(register_key)
    return hold_against(row, asks, recorded.days, recorded.lead_times.get(key))


def _security(asks: Asks) -> Outcome:
    """Open until the guarantee is there, also when a bank has promised us a facility."""
    amount = asks.largest("amount_kes")
    asked = f"of KES {amount:,.0f}" if amount else "(amount not read: check)"
    return Outcome(
        Status.PARTIAL,
        f"Tender security {asked} to arrange with a bank or insurer, in the form the tender"
        f' asks: "{asks.text}"',
    )


@cache
def _answered_by() -> dict[str, tuple[str, str | None]]:
    return {i.key: (i.answered_by, i.answer_key) for i in definitions().items}


def _lead_times() -> dict[str, str | None]:
    """Of the newest catalogue, where the Compliance Officer corrects them; else the sample's."""
    sample = {item.key: item.lead_time for item in definitions().items}
    newest = CatalogueItem.objects.order_by("-version_id").first()
    if newest is None:
        return sample
    rows = CatalogueItem.objects.filter(version_id=newest.version_id)
    return sample | dict(rows.values_list("key", "lead_time"))
