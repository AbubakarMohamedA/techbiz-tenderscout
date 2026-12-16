"""Learned tenders for the catalogue tests: made-up requirements, as the extractor stores them."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from django.utils import timezone

from tenderscout.db.models import Requirement, SourceCitation, TrainingRecord
from tests.db.factories import make_document, make_tender

type Asked = str | dict[str, Any]


def learned(
    *asked: Asked,
    status: str | None = "DONE",
    learned_at: datetime | None = None,
    checked: bool = False,
    **tender: Any,
) -> Any:
    """A tender with its requirements: a text, or the columns that differ from a plain mandatory
    item. `status=None` is a tender of the nightly run, which has no training record."""
    row = make_tender(**({"method_code": "OPEN", "is_software": True} | tender))
    document = make_document(row, title="Tender document", sha256=f"{row.pk:064x}")
    for page, values in enumerate(asked, start=1):
        columns = {"text": values} if isinstance(values, str) else values
        requirement = Requirement.objects.create(
            **({"tender": row, "stage": "MANDATORY", "is_pass_fail": True} | columns)
        )
        SourceCitation.objects.create(
            requirement=requirement,
            document=document,
            page=page,
            snippet=requirement.text,
            match="EXACT",
        )
    if status is not None:
        now = timezone.now()
        TrainingRecord.objects.create(
            tender=row,
            status=status,
            learned_at=learned_at or now,
            verified_at=now if checked else None,
        )
    return row
