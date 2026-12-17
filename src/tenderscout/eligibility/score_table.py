"""The lines that a tender scores, and how the marks count (§11.9.1, steps 2 to 4): its scoring tables,
else its scored requirements, else its yes/no requirements."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any

from tenderscout.checklists.asked import Source, source_of
from tenderscout.db.models import EvaluationTable, Requirement, Tender, TenderFact
from tenderscout.eligibility.marking import Item
from tenderscout.eligibility.matching import Matched
from tenderscout.eligibility.outcome import Status
from tenderscout.eligibility.store import Examined
from tenderscout.eligibility.verdict import ALL_LOTS
from tenderscout.facts.choice import plain
from tenderscout.facts.observation import WITH_VALUE
from tenderscout.facts.scores import METHOD, WEIGHTS, Basis, score_role
from tenderscout.scoring import threshold

ONE = Decimal(1)
_NOT_READ = "The tender gives points, but its scoring table could not be read: score it by hand."
_FROM_REQUIREMENTS = (
    "No scoring table was stored, so this one is put together from the scored requirements, which"
    " add up to {} marks: compare it with the document."
)


class ScoreBasis(StrEnum):
    """`tender_score.basis`. TYPICAL_SCHEME comes with the Scoring Guide (§11.9.3)."""

    TENDER_TABLE = "TENDER_TABLE"
    YES_NO_SHARE = "YES_NO_SHARE"


@dataclass(frozen=True)
class ScoreTable:
    """What is marked for one lot."""

    basis: ScoreBasis | None  # None: there is nothing to score
    items: tuple[Item, ...] = ()
    matched: tuple[Matched, ...] = ()  # yes/no requirements, already held against us
    total: Decimal = Decimal(0)  # the marks that make 100
    pass_mark: Decimal | None = None  # out of 100
    pass_basis: str | None = None
    has_tables: bool = False  # `check_bid` can compare the marks with every minimum
    award: Award = field(default_factory=lambda: Award())
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Award:
    """What the technical score does (§11.9.1, step 4)."""

    role: str | None = None
    method: str | None = None
    technical: Decimal | None = None  # shares, such as 0.8 and 0.2
    financial: Decimal | None = None

    @property
    def text(self) -> str:
        if self.role == "GATE":
            return (
                "The technical score is only a gate: among the bids that pass,"
                " price decides."
            )
        if self.technical:
            share = _pct(self.technical)
            rest = _pct(
                1 - self.technical if self.financial is None else self.financial
            )
            name = self.method or "Weighted"
            return f"{name} {share}/{rest}: the technical score counts {share}%."
        if self.role:
            return "The technical score counts in the award; the weights were not read."
        return "How price counts in the award was not read."


def lots_of(examined: Examined) -> list[str]:
    """Each lot by itself, as a bidder may win one and fail another; or ALL."""
    tables = EvaluationTable.objects.filter(tender=examined.tender)
    scored = set(tables.values_list("lot_no", flat=True)) - {ALL_LOTS}
    return sorted(examined.case.lots | scored) or [ALL_LOTS]


def score_table(examined: Examined, lot: str) -> ScoreTable:
    tables = _tables(examined.tender, lot)
    scored = [t for t in tables if t.pass_basis != Basis.ALL_ITEMS]
    award = _award(examined.tender, scored or tables)
    if scored:
        return _from_tables(tables, scored, award)
    if tables:
        mandatory = _yes_no(examined, lot, ("MANDATORY",))
        items = tuple(
            _item(c, t) for t in tables for c in t.evaluationcriterion_set.all()
        )
        return ScoreTable(
            ScoreBasis.YES_NO_SHARE,
            items,
            mandatory,
            Decimal(len(items) + len(mandatory)),
            pass_basis=Basis.ALL_ITEMS.value,
            has_tables=True,
            award=award,
        )
    if marked := [r for r in _requirements(examined, lot) if r.max_score]:
        return _from_requirements(examined.tender, marked, award)
    if examined.tender.passmark is not None or award.technical:
        return ScoreTable(None, award=award, notes=(_NOT_READ,))
    asked = _yes_no(examined, lot, ("MANDATORY", "TECHNICAL"))
    if not asked:
        return ScoreTable(None, award=award, notes=("No requirements were read yet.",))
    basis, total = ScoreBasis.YES_NO_SHARE, Decimal(len(asked))
    return ScoreTable(basis, matched=asked, total=total, award=award)


def yes_no_item(match: Matched) -> Item:
    requirement = match.requirement
    return Item(
        requirement.text,
        ONE,
        source_of(requirement),
        code=requirement.code,
        requirement=requirement,
        citation_id=_citation_id(requirement),
    )


# The tender's own tables -----------------------------------------------------------------------


def _tables(tender: Tender, lot: str) -> list[Any]:
    rows = EvaluationTable.objects.filter(tender=tender, lot_no__in={lot, ALL_LOTS})
    return list(
        rows.order_by("id").prefetch_related(
            "evaluationcriterion_set__requirement__sourcecitation_set__document",
            "evaluationcriterion_set__sourcecitation_set__document",
        )
    )


def _from_tables(
    tables: Sequence[Any], scored: Sequence[Any], award: Award
) -> ScoreTable:
    limits = {limit.percent if (limit := threshold(t)) else None for t in scored}
    total = sum((t.marks_total for t in scored), Decimal(0))
    items = tuple(_item(c, t) for t in scored for c in t.evaluationcriterion_set.all())
    notes = []
    if (added := sum((i.max_marks for i in items), Decimal(0))) != total:
        notes.append(
            f"The criteria add up to {added.normalize():f} marks, but the tender says"
            f" {total.normalize():f}: compare them with the document."
        )
    # Pass or fail items beside the marks earn none, but each has to be met.
    beside = tuple(
        _item(c, t)
        for t in tables
        if t not in scored
        for c in t.evaluationcriterion_set.all()
    )
    return ScoreTable(
        ScoreBasis.TENDER_TABLE,
        items + beside,
        total=total,
        pass_mark=limits.pop() if len(limits) == 1 else None,
        pass_basis=_same(t.pass_basis for t in scored),
        has_tables=True,
        award=award,
        notes=tuple(notes),
    )


def _item(criterion: Any, table: Any) -> Item:
    citations = sorted(criterion.sourcecitation_set.all(), key=lambda row: row.pk)
    cited = citations[0] if citations else None
    doubt = "words not found on that page: check"
    missing = cited is None or cited.match == "NOT_FOUND"
    return Item(
        criterion.criterion,
        criterion.max_marks or ONE,
        Source(
            cited and cited.document,
            cited and cited.page,
            cited and cited.sheet,
            cited and cited.snippet,
            criterion.code,
            table.lot_no,
            doubt if missing else None,
        ),
        code=criterion.code,
        min_score=criterion.min_score,
        bands=criterion.bands,
        is_objective=criterion.is_objective,
        requirement=criterion.requirement,
        criterion_id=criterion.pk,
        citation_id=cited and cited.pk,
        is_item=criterion.max_marks is None,
    )


# Requirements ----------------------------------------------------------------------------------


def _from_requirements(
    tender: Tender, marked: Sequence[Requirement], award: Award
) -> ScoreTable:
    total = sum((r.max_score or Decimal(0) for r in marked), Decimal(0))
    items = tuple(
        Item(
            requirement.text,
            requirement.max_score or ONE,
            source_of(requirement),
            code=requirement.code,
            requirement=requirement,
            citation_id=_citation_id(requirement),
        )
        for requirement in marked
    )
    return ScoreTable(
        ScoreBasis.TENDER_TABLE,
        items,
        total=total,
        pass_mark=tender.passmark,
        pass_basis=Basis.SCORE.value if tender.passmark is not None else None,
        award=award,
        notes=(_FROM_REQUIREMENTS.format(f"{total.normalize():f}"),),
    )


def _requirements(examined: Examined, lot: str) -> list[Requirement]:
    found = [m.requirement for m in examined.case.matches]
    return [r for r in found if r.stage == "TECHNICAL" and _is_of(r, lot)]


def _yes_no(examined: Examined, lot: str, stages: Iterable[str]) -> tuple[Matched, ...]:
    return tuple(
        m
        for m in examined.case.matches
        if m.requirement.stage in stages
        and _is_of(m.requirement, lot)
        and m.outcome.status is not Status.NOT_APPLICABLE
    )


def _is_of(requirement: Requirement, lot: str) -> bool:
    return lot == ALL_LOTS or (requirement.lot_no or ALL_LOTS) in (lot, ALL_LOTS)


def _citation_id(requirement: Requirement) -> int | None:
    ids = [row.pk for row in requirement.sourcecitation_set.all()]
    return min(ids, default=None)


# The award -------------------------------------------------------------------------------------


def _award(tender: Tender, tables: Sequence[Any]) -> Award:
    facts = {
        fact.key: plain(fact)
        for fact in TenderFact.objects.filter(
            tender=tender,
            lot_no=ALL_LOTS,
            key__in=(METHOD, *WEIGHTS),
            is_chosen=True,
            state__in=WITH_VALUE,
        )
    }
    method = facts.get(METHOD)
    if tables:
        role = _same(t.score_role for t in tables)
        technical = _same(t.weight_technical for t in tables)
        financial = _same(t.weight_financial for t in tables)
    else:
        technical, financial = (_share(facts.get(key)) for key in WEIGHTS)
        role = score_role(method, technical)
    name = method.replace("_", " ") if isinstance(method, str) else None
    return Award(role, name, technical, financial)


def _share(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return Decimal(str(value)) if 0 <= value <= 1 else None


def _same(values: Iterable[Any]) -> Any:
    """The value if all tables have the same."""
    found = set(values)
    return found.pop() if len(found) == 1 else None


def _pct(share: Decimal) -> str:
    return f"{(share * 100).normalize():f}"
