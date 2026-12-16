"""Where an extracted item is cited, and with which words (§10.2 steps 3-4, §13.5, ADR 0023).

The stored quote is what the page says, so anyone can find it in the document: Claude's own
version of the words is replaced by the page's, and a wrong chunk id is corrected.
"""

from __future__ import annotations

import pytest

from tests.extract.conftest import EXPERIENCE, Script, TenderInTest, item
from tests.extract.test_extraction import Run, extract

pytestmark = [pytest.mark.fr("FR-020"), pytest.mark.django_db]


def test_a_nearly_equal_snippet_is_stored_with_the_documents_own_words(
    tender: TenderInTest, script: Script, ask_claude: Run
) -> None:
    """Tables laid out in columns put a "Yes" inside a wrapped cell; Claude quotes the cell as
    one sentence."""
    layout = (
        "Evaluation Requirement             Is Document Required ?\n"
        "A COPY OF VALID SINGLE BUSINESS PERMIT        Yes\n"
        "FROM THE RESPECTIVE COUNTY GOVERNMENT FOR THE YEAR 2026\n"
    )
    chunk = tender.chunk(layout, page=77)
    joined = (
        "A COPY OF VALID SINGLE BUSINESS PERMIT FROM THE RESPECTIVE COUNTY GOVERNMENT"
        " FOR THE YEAR 2026"
    )
    script.extract = [item(chunk, joined, page=77, normalised={"year": 2026})]

    extract(tender, ask_claude)

    (row,) = tender.requirements()
    citation = tender.citation(row)
    assert citation.match == "NEAR"
    assert (
        row.source_snippet
        == citation.snippet
        == (
            "A COPY OF VALID SINGLE BUSINESS PERMIT Yes FROM THE RESPECTIVE COUNTY GOVERNMENT"
            " FOR THE YEAR 2026"
        )
    )
    assert "unconfirmed" not in row.normalised  # the figure is still in the quote


def test_an_exact_snippet_is_stored_as_the_page_writes_it(
    tender: TenderInTest, script: Script, ask_claude: Run
) -> None:
    """Exact once case, spacing and joined letters are set aside; the stored words keep them."""
    chunk = tender.chunk(
        "n)  Beneﬁcial  Ownership Information:\nWe commit to provide", page=82
    )
    claude = "Beneficial Ownership Information: We commit to provide"
    script.extract = [item(chunk, claude, page=82)]

    extract(tender, ask_claude)

    (row,) = tender.requirements()
    assert tender.citation(row).match == "EXACT"
    assert row.source_snippet == "Beneﬁcial Ownership Information: We commit to provide"


def test_words_that_cannot_be_counted_alike_keep_claudes_snippet(
    tender: TenderInTest, script: Script, ask_claude: Run
) -> None:
    """A character that becomes two words when compared ("½" is "1⁄2") makes the page's words
    hard to line up with the snippet: the item keeps Claude's words, still verified."""
    chunk = tender.chunk(
        "MR5 Turnover of KES ½ million in each of the last 2 years", page=4
    )
    claude = "MR5 Turnover of KES 1/2 million in each of the last 2 years"
    script.extract = [item(chunk, claude, page=4)]

    extract(tender, ask_claude)

    (row,) = tender.requirements()
    assert tender.citation(row).match == "EXACT"
    assert row.source_snippet == claude


def test_a_snippet_cited_on_the_wrong_chunk_is_found_in_the_others_sent(
    tender: TenderInTest, script: Script, ask_claude: Run
) -> None:
    form = tender.chunk("Form of Tender\nWe offer to supply the services.", page=134)
    tender.chunk(
        f"Technical evaluation\n{EXPERIENCE}", page=2, title="Evaluation_Criteria.pdf"
    )
    script.extract = [item(form, EXPERIENCE, page=134, stage="TECHNICAL")]

    extract(tender, ask_claude)

    (row,) = tender.requirements()
    assert tender.citation(row).match == "EXACT"
    assert (row.source_document.title, row.source_page) == (
        "Evaluation_Criteria.pdf",
        2,
    )
