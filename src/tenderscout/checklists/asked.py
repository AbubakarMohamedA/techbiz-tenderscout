"""What one tender asks for, as checklist items, each with where it was read (§15.10.3)."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field

from tenderscout.catalogue.matching import match, ruled_out
from tenderscout.checklists.usual import Values, number, stated
from tenderscout.compliance.command import is_key
from tenderscout.db.models import Document, Requirement, Tender, TenderSource
from tenderscout.facts.display import place

MAX_WORDS = 300  # characters of the tender's own text in a line
# Requirement types (§10.3) that the sample's checklists hold under another key.
SAME_ITEM = {
    "JV_LETTER_OF_INTENT": "JV_LETTER_OF_INTENT_SIGNED",
    "LOCAL_CONTENT_40PCT": "FOREIGN_LOCAL_CONTENT_40PCT",
    "NO_PUBLIC_OFFICIALS": "NOT_PUBLIC_OFFICER_RELATIVE",
}


@dataclass(frozen=True)
class Source:
    """Where a requirement was read."""

    document: Document | None
    page: int | None
    sheet: str | None
    snippet: str | None
    code: str | None
    lot: str
    doubt: str | None  # why a person has to look at the page

    @property
    def clause(self) -> str | None:
        """The sheet and the tender's own number, as the `citation` table has no sheet column."""
        sheet = [f"sheet {self.sheet}"] if self.sheet else []
        return ", ".join([*sheet, *([self.code] if self.code else [])]) or None

    def as_text(self) -> str:
        if self.document is None:
            return "source not recorded"
        document = self.document
        name = document.title or document.pack_path or f"document {document.pk}"
        parts = [f"«{name}»", *place(self)]
        parts += [self.code] if self.code else []
        parts += [f"lot {self.lot}"] if self.lot != "ALL" else []
        return ", ".join(parts) + (f" [{self.doubt}]" if self.doubt else "")


@dataclass(frozen=True)
class Mention:
    """One requirement that asks for an item."""

    words: str
    values: Values
    source: Source


@dataclass
class Asked:
    read: int  # how many requirements; 0: the tender has not been read
    items: dict[str, list[Mention]] = field(default_factory=dict)
    unrecognised: list[Mention] = field(default_factory=list)
    # The tender speaks of it, but says that it is not required.
    ruled_out: dict[str, Mention] = field(default_factory=dict)
    # The portal asks for it: what it says.
    on_portal: dict[str, str] = field(default_factory=dict)

    def values(self, key: str) -> Values:
        """Every value that the tender states for an item, over all its lots."""
        found: Values = {}
        for mention in self.items.get(key, []):
            for name, values in mention.values.items():
                found.setdefault(name, set()).update(values)
        return found


def asked_by(tender: Tender, standard: Collection[str]) -> Asked:
    """`standard` holds the keys of the checklist the tender is compared with."""
    rows = tender.requirement_set.select_related("source_document").prefetch_related(
        "sourcecitation_set__document"
    )
    requirements = list(rows.order_by("pk"))
    asked = Asked(read=len(requirements), on_portal=_on_portal(tender))
    for requirement in requirements:
        keys, recognised = match(requirement.requirement_type, requirement.text)
        mention = Mention(
            _shortened(requirement.text),
            stated(requirement.normalised),
            source_of(requirement),
        )
        # A type the extractor made up becomes an item only if it can be a key of the register.
        if not recognised or not all(is_key(key) for key in keys):
            asked.unrecognised.append(mention)
            continue
        for key in sorted(keys):
            item = key if key in standard else SAME_ITEM.get(key, key)
            asked.items.setdefault(item, []).append(mention)
        for key in ruled_out(requirement.requirement_type, requirement.text):
            asked.ruled_out.setdefault(key, mention)
    return asked


def _on_portal(tender: Tender) -> dict[str, str]:
    """What the portal asks for itself, whatever the documents say."""
    found = {}
    if TenderSource.objects.filter(tender=tender, portal="EGP").exists():
        found["EGP_SUPPLIER_REG"] = "needed, as the tender is on e-GP"
    securities = {
        "TENDER_SECURITY": tender.tender_security_text,
        "PERFORMANCE_SECURITY": tender.performance_security_text,
    }
    for key, text in securities.items():  # as `portals.egp.record` writes them
        if text and text.startswith("Applicable"):
            found[key] = f"{text} on the portal"
    if tender.tender_security_amount:
        amount = number(float(tender.tender_security_amount))
        found["TENDER_SECURITY"] = f"KES {amount} on the portal"
    return found


def source_of(requirement: Requirement) -> Source:
    rows = sorted(
        requirement.sourcecitation_set.all(),
        key=lambda row: (row.match == "NOT_FOUND", row.pk),
    )
    code, lot = requirement.code, requirement.lot_no or "ALL"
    if rows:
        best = rows[0]
        missing = best.match == "NOT_FOUND"
        doubt = "words not found on that page: check" if missing else None
        return Source(
            best.document, best.page, best.sheet, best.snippet, code, lot, doubt
        )
    return Source(
        requirement.source_document,
        requirement.source_page,
        None,
        requirement.source_snippet,
        code,
        lot,
        "words not compared with that page: check",
    )


def _shortened(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= MAX_WORDS else text[: MAX_WORDS - 1] + "…"
