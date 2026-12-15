"""A22: the same evaluation inputs give equivalent answers in both modes.

`make live` runs it deliberately, with CLAUDE_CODE_OAUTH_TOKEN_FILE and ANTHROPIC_API_KEY_FILE
exported and GOLDEN_SOURCE_DIR set. It costs money and uses the subscription. Until FR-020
supplies the real extraction prompt it uses a small one of its own, on tenders that are not held
back. The comparison itself is checked offline below.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from tenderscout.evaluation.fixtures import load_fixtures
from tenderscout.evaluation.sources import SourceFolder
from tenderscout.llm import factory
from tenderscout.llm.client import LLMClient
from tests.evaluation.conftest import GOLDEN, sources
from tests.llm.conftest import LlmEnv
from tests.llm.fake_client import FakeClaude

__all__ = ["sources"]

pytestmark = pytest.mark.fr("FR-005")

real_client = factory.make_client  # taken before the fake replaces it
TENDERS = 3
TOLERANCE = 0.9  # share of requirements both modes must find

SYSTEM = "You read Kenyan public tenders. List every mandatory requirement on the page."
QUESTION = (
    "List each requirement with its own number or code as printed (empty if it has none) "
    "and its first eight words, exactly as printed."
)


class Found(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    first_words: str


class Page(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirements: list[Found]


def _keys(page: Page) -> set[str]:
    return {
        "".join(c for c in item.first_words.lower() if c.isalnum())
        for item in page.requirements
    }


def agreement(one: Page, other: Page) -> float:
    """The share of all requirements found that both found; 1.0 when both found none."""
    a, b = _keys(one), _keys(other)
    return len(a & b) / len(a | b) if a | b else 1.0


def compare(
    clients: tuple[LLMClient, LLMClient], pages: Mapping[str, str], model: str
) -> dict[str, float]:
    def read(client: LLMClient, text: str) -> Page:
        user = f"<documents>\n{text}\n</documents>\n\n{QUESTION}"
        return client.complete_json("EXTRACT", SYSTEM, user, Page, model)

    return {
        name: agreement(read(clients[0], text), read(clients[1], text))
        for name, text in pages.items()
    }


def evaluation_pages(folder: SourceFolder) -> dict[str, str]:
    """For each tender, the page with the most mandatory requirements."""
    pages: dict[str, str] = {}
    for fixture in load_fixtures(GOLDEN):
        cites = [r.citation for r in fixture.mandatory if r.citation]
        places = [(c.file, c.page) for c in cites if c.page is not None]
        if not places:
            continue
        file, page = max(sorted(set(places)), key=places.count)
        if text := folder.page_text(fixture.tid, file, page):
            pages[fixture.tid] = text
        if len(pages) == TENDERS:
            break
    return pages


# Test: Same evaluation inputs give equivalent outputs in both modes (A22, run manually against
# real services)
@pytest.mark.live
def test_both_modes_give_equivalent_answers(
    settings: Any, sources: SourceFolder
) -> None:
    env = settings.TENDERSCOUT_ENV
    if not (env.llm.oauth_token and env.llm.api_key):
        pytest.fail(
            "A22 needs both credentials: CLAUDE_CODE_OAUTH_TOKEN_FILE and "
            "ANTHROPIC_API_KEY_FILE"
        )

    def client(mode: str) -> LLMClient:
        settings.TENDERSCOUT_ENV = replace(env, llm=replace(env.llm, auth_mode=mode))
        return real_client(lambda usage: None)

    clients = (client("subscription"), client("api_key"))
    shares = compare(clients, evaluation_pages(sources), env.llm.model_extract)
    assert len(shares) == TENDERS
    assert min(shares.values()) >= TOLERANCE, shares


def _page(*words: str) -> Page:
    return Page(requirements=[Found(code="", first_words=w) for w in words])


def test_the_comparison_finds_missing_requirements() -> None:
    assert agreement(_page("Valid tax", "CR12"), _page("valid  TAX.", "CR12")) == 1
    assert agreement(_page("a", "b", "c", "d"), _page("a", "b")) == 0.5
    assert agreement(_page(), _page()) == 1
    assert agreement(_page("a"), _page()) == 0


def test_both_clients_get_the_same_input(fake_llm: FakeClaude) -> None:
    fake_llm.script = [_page("a", "b"), _page("a")]
    clients = (fake_llm.client(), fake_llm.client())
    assert compare(clients, {"T01": "Text"}, "claude-sonnet-5-5") == {"T01": 0.5}
    assert fake_llm.calls[0] == fake_llm.calls[1]


def test_the_pages_hold_mandatory_requirements(sources: SourceFolder) -> None:
    pages = evaluation_pages(sources)
    assert len(pages) == TENDERS
    held_back = {f.tid for f in load_fixtures(GOLDEN, include_held_back=True)}
    held_back -= {f.tid for f in load_fixtures(GOLDEN)}
    assert not held_back & set(pages)
    assert all(len(text) > 200 for text in pages.values())


def test_the_live_test_says_what_it_needs(llm_env: LlmEnv, settings: Any) -> None:
    llm_env(oauth_token="", api_key="")
    run: Callable[..., None] = test_both_modes_give_equivalent_answers
    with pytest.raises(pytest.fail.Exception, match="A22 needs both credentials"):
        run(settings, None)
