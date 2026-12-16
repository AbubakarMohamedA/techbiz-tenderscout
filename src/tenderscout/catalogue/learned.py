"""The tenders the bot has learned, as the catalogue counts them (§15.5 step 1)."""

from __future__ import annotations

from collections.abc import Iterable

from django.db.models import Exists, OuterRef, Q, QuerySet

from tenderscout.catalogue.counting import Asked, CountedTender, citation
from tenderscout.catalogue.matching import match
from tenderscout.db.models import Requirement, Tender, TenderSource
from tenderscout.evaluation.normalise import thresholds
from tenderscout.portals.by_hand import normalise_ref


def learned_rows() -> QuerySet[Tender]:
    """Newest first: tenders whose training record is DONE, and software tenders of the nightly
    run, which have no training record. A tender without requirements was not read."""
    trained = Q(trainingrecord__status="DONE")
    nightly = Q(trainingrecord=None, is_software=True)
    has_requirements = Exists(Requirement.objects.filter(tender=OuterRef("pk")))
    return (
        Tender.objects.filter(trained | nightly)
        .filter(has_requirements)
        .select_related("trainingrecord", "pe")
        .order_by("-first_seen_at", "-pk")
    )


def count_tender(tender: Tender) -> CountedTender:
    record = getattr(tender, "trainingrecord", None)
    counted = CountedTender(
        method=tender.method_code,
        entity_type=tender.pe.type if tender.pe else None,
        checked=bool(record and record.verified_at),
        asks={},
        learned=True,
        learned_at=record.learned_at if record else tender.first_seen_at,
    )
    requirements = tender.requirement_set.prefetch_related(
        "sourcecitation_set__document"
    )
    for requirement in requirements.order_by("pk"):
        keys, recognised = match(requirement.requirement_type, requirement.text)
        counted.unmatched += not recognised
        for key in keys:
            _add(counted.asks.setdefault(key, Asked()), tender, requirement)
    return counted


def _add(asked: Asked, tender: Tender, requirement: Requirement) -> None:
    asked.stage = asked.stage or requirement.stage
    if requirement.stage == "MANDATORY" and requirement.is_pass_fail is not False:
        asked.knockout = True
    for name, values in thresholds(requirement.normalised or {}).items():
        texts = {f"{v:,g}" if isinstance(v, float) else v for v in values}
        asked.thresholds.setdefault(name, set()).update(texts)
    if asked.citation is None:
        reference = tender.tender_ref or f"tender {tender.pk}"
        for source in requirement.sourcecitation_set.all():
            if source.match != "NOT_FOUND":
                title = source.document.title
                asked.citation = citation(reference, title, source.page, requirement.pk)
                break


def identities(tenders: Iterable[Tender]) -> tuple[set[str], set[str]]:
    """Normalised references and e-GP Tender IDs, to recognise the tenders of the sample."""
    rows = list(tenders)
    references = {normalise_ref(t.tender_ref or "") for t in rows} - {""}
    sources = TenderSource.objects.filter(tender__in=rows, portal="EGP")
    return references, set(sources.values_list("portal_key", flat=True))
