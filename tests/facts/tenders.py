"""The facts of four analysed tenders as their documents state them (T05, T14, T15, T17), and how
a test puts them in the database. Snippets are short quotes; `text` names the source text each
comes from, so that `test_real_sources` can look them up where the texts are.

T05 and T14 are held back from prompt and rule work (tests/golden/README.md). FR-072 names them in
its tests, so they are used here as cases only: no rule in the code was made from them."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tenderscout.db.models import DocChunk, OpenQuestion, TenderFact
from tenderscout.facts import Observation, Quote, SourceKind
from tests.db.factories import make_document, make_tender

K = SourceKind


@dataclass(frozen=True)
class Stated:
    tid: str
    text: str  # the source text: how its file name starts
    key: str
    source: SourceKind
    value: Any
    page: int
    snippet: str


T17_TDS = Stated(
    "T17", "39571-", "closing_at", K.TDS, "2026-12-23T11:00:00+03:00", 56,
    "THE DEADLINE FOR TENDER SUBMISSION IS: Auto 23/12/2026 11:00:",
)  # fmt: skip
T17_INVITATION = Stated(
    "T17", "Document_by_PE_", "closing_at", K.INVITATION,
    "2026-12-17T11:00:00+03:00", 1,
    "Completed tenders must be submitted on or before 17th December, 2026 at 11.00 AM",
)  # fmt: skip
T17_DAYS = Stated(
    "T17", "39571-", "bid_validity_days", K.TDS, 180, 53,
    "THE TENDER VALIDITY PERIOD SHALL BE Manual 180 DAYS",
)  # fmt: skip
T05_COVER = Stated(
    "T05", "1796314626916-", "closing_at", K.INVITATION,
    "2026-12-11T10:30:00+03:00", 1,
    "CLOSING DATE: 11TH DECEMBER 2026 AT 10.30 A.M",
)  # fmt: skip
T05_ADDENDUM = Stated(
    "T05", "1796733089957-", "closing_at", K.ADDENDUM,
    "2026-12-15T10:00:00+03:00", 1,
    'The tender closing date will be 15" December 2026 at 10:00am',
)  # fmt: skip
T14_COVER = Stated(
    "T14", "39249-", "method", K.EGP_COVER, "DIRECT", 1, "Direct Procurement"
)
T14_INVITATION = Stated(
    "T14", "Document_by_PE_", "method", K.INVITATION, "OPEN", 1,
    "Tendering will be conducted under open competitive method",
)  # fmt: skip
T15_COVER = Stated(
    "T15", "39296-", "method", K.EGP_COVER, "RFQ", 1,
    "Procurement Method: Request for Quotation",
)  # fmt: skip
T15_INVITATION = Stated(
    "T15", "Document_by_PE_", "method", K.INVITATION, "OPEN", 1,
    "Tendering will be conducted under open competitive method (National)",
)  # fmt: skip
ALL_STATED = (
    T17_TDS, T17_INVITATION, T17_DAYS, T05_COVER, T05_ADDENDUM, T14_COVER, T14_INVITATION,
    T15_COVER, T15_INVITATION,
)  # fmt: skip


class TenderInTest:
    """A tender with one processed document per source text."""

    def __init__(self, **values: Any) -> None:
        self.row = make_tender(**values)
        self.id: int = self.row.pk
        self.documents: dict[str, Any] = {}

    def document(self, name: str) -> Any:
        if name not in self.documents:
            sha = f"{self.id:032x}{len(self.documents):032x}"
            self.documents[name] = make_document(
                self.row, title=name.strip("-_"), sha256=sha
            )
        return self.documents[name]

    def quote(self, name: str, snippet: str, page: int = 1) -> Quote:
        """A quote that really is on that page of the document."""
        document = self.document(name)
        DocChunk.objects.create(
            document=document, page_from=page, page_to=page, text=snippet
        )
        return Quote(document.pk, snippet, page)

    def seen(self, stated: Stated) -> Observation:
        return Observation(
            stated.key,
            stated.source,
            stated.value,
            quote=self.quote(stated.text, stated.snippet, stated.page),
        )

    def facts(self, key: str = "closing_at") -> list[Any]:
        rows = TenderFact.objects.filter(tender=self.row, key=key)
        return list(rows.order_by("precedence", "id"))

    def fact(self, source: SourceKind, key: str = "closing_at") -> Any:
        return TenderFact.objects.get(tender=self.row, key=key, source_kind=source)

    def chosen(self, key: str = "closing_at") -> Any:
        return TenderFact.objects.get(tender=self.row, key=key, is_chosen=True)

    def questions(self, status: str = "OPEN") -> list[str]:
        rows = OpenQuestion.objects.filter(tender=self.row, status=status)
        return list(rows.order_by("id").values_list("question", flat=True))
