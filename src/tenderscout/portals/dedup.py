"""Cross-portal de-duplication (§6.2.4, ADR 0035).

A tender listed on one portal is the same as one already recorded from the other portal when both
have the same procuring entity and either

- the same normalised reference (upper-case, no spaces or punctuation), or
- titles at least 0.92 similar and the same closing date (in Africa/Nairobi).

Then it is kept as one `tender` with a `tender_source` row per portal. Two tenders on the same
portal are never merged: each has its own key there. Where more than one tender would fit equally
well, nothing is guessed and the listed tender stays separate.
"""

from __future__ import annotations

import re
from datetime import datetime, time, timedelta
from difflib import SequenceMatcher
from zoneinfo import ZoneInfo

from django.db import connection
from django.db.models import Exists, OuterRef

from tenderscout.db.models import Tender, TenderSource
from tenderscout.portals.by_hand import normalise_ref as _normalise
from tenderscout.portals.types import TenderStub

TITLE_SIMILARITY = 0.92
NAIROBI = ZoneInfo("Africa/Nairobi")
BY_REFERENCE = "reference"
BY_TITLE = "title"
_LOCK_SPACE = 14014  # pg_advisory_xact_lock(space, entity id): this module's locks
_WORDS = re.compile(r"[\W_]+")


def normalise_ref(reference: str | None) -> str:
    """Upper-case, no spaces or punctuation (§6.2.4); "" when there is none."""
    return _normalise(reference or "")


def title_similarity(a: str, b: str) -> float:
    """0 to 1, ignoring case, spacing and punctuation."""
    left, right = _plain(a), _plain(b)
    if not left or not right:
        return 0.0
    return SequenceMatcher(None, left, right, autojunk=False).ratio()


def find_twin(stub: TenderStub, pe_id: int) -> tuple[Tender, str] | None:
    """The tender recorded from another portal that `stub` is, and how it was matched.
    `pe_id` is the stub's procuring entity.

    Call inside the transaction that records the tender: it takes a lock per procuring entity,
    so two portals' runs cannot both record the same tender as new at the same time.
    """
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [_LOCK_SPACE, pe_id])
    here = TenderSource.objects.filter(tender=OuterRef("pk"), portal=stub.portal)
    elsewhere = TenderSource.objects.filter(tender=OuterRef("pk")).exclude(
        portal=stub.portal
    )
    candidates = Tender.objects.filter(Exists(elsewhere), ~Exists(here), pe_id=pe_id)
    normalised = normalise_ref(stub.tender_ref)
    if normalised:
        same = list(candidates.filter(tender_ref_normalised=normalised)[:2])
        if len(same) == 1:
            return same[0], BY_REFERENCE
        if same:
            return None
    if stub.close_at is None:
        return None
    day = stub.close_at.astimezone(NAIROBI).date()
    start = datetime.combine(day, time.min, tzinfo=NAIROBI)
    scored = sorted(
        (
            (title_similarity(stub.title, tender.title), tender)
            for tender in candidates.filter(
                closing_at__gte=start, closing_at__lt=start + timedelta(days=1)
            )
        ),
        key=lambda pair: pair[0],
        reverse=True,
    )
    if not scored or scored[0][0] < TITLE_SIMILARITY:
        return None
    if len(scored) > 1 and scored[1][0] == scored[0][0]:
        return None
    return scored[0][1], BY_TITLE


def _plain(title: str) -> str:
    return " ".join(_WORDS.sub(" ", title).casefold().split())
