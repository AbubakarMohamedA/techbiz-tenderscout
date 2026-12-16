"""Is the quoted passage really on that page (§13.5)?"""

from __future__ import annotations

import pytest

from tenderscout.db.models import DocChunk
from tenderscout.documents.quotes import find_quote, match_quote
from tests.db.factories import make_document, make_tender

pytestmark = pytest.mark.fr("FR-072")

PAGE = """6.   Completed tenders must be submitted on or before 17th December, 2026 at
     11.00 AM through the EGP system. Only qualiﬁed ﬁrms may tender.
     The security is KES 5,000,000.00."""


@pytest.mark.parametrize(
    ("snippet", "found"),
    [
        ("submitted on or before 17th December, 2026 at 11.00 AM", "EXACT"),
        ("ONLY QUALIFIED FIRMS", "EXACT"),
        ("The security is KES 5,000,000.00", "EXACT"),
        ("Completed tenders must be submited on or before 17th December, 2026", "NEAR"),
        ("tenders must be submitted on or before 18th December, 2026", "NOT_FOUND"),
        ("The security is KES 5,000", "NOT_FOUND"),
        ("before 7th December, 2026", "NOT_FOUND"),
        ("Tenders are valid for 120 days", "NOT_FOUND"),
        ("...", "NOT_FOUND"),
    ],
)
def test_small_slips_are_near_but_other_digits_are_not(
    snippet: str, found: str
) -> None:
    assert match_quote(PAGE, snippet) == found


def test_nothing_is_found_in_an_empty_page() -> None:
    assert match_quote("", "Closing date") == "NOT_FOUND"


@pytest.mark.django_db
def test_a_quote_is_looked_up_on_its_page_or_sheet() -> None:
    document = make_document(make_tender())
    texts = {"Tender Data Sheet": "The closing date is", "Form": "Pass mark: 80"}
    for number, (section, text) in enumerate(texts.items(), start=1):
        DocChunk.objects.create(
            document=document,
            section=section,
            page_from=number,
            page_to=number,
            text=text,
        )

    def found(snippet: str, page: int | None, sheet: str | None = None) -> str:
        return find_quote(document.pk, snippet, page=page, sheet=sheet)

    assert found("closing date", 1) == "EXACT"
    assert found("closing date", 2) == "NOT_FOUND"
    assert found("Pass mark: 80", None, "Form") == "EXACT"
    assert found("Pass mark: 80", None, "Other") == "NOT_FOUND"


@pytest.mark.django_db
def test_a_passage_over_two_chunks_of_a_page_is_found() -> None:
    document = make_document(make_tender())
    for text in ("Tenders close on", "23 December 2026"):
        DocChunk.objects.create(document=document, page_from=4, page_to=4, text=text)
    snippet = "close on 23 December 2026"
    assert find_quote(document.pk, snippet, page=4, sheet=None) == "EXACT"
