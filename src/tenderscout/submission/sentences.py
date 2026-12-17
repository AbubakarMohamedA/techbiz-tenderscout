"""The tender's text as sentences with their place, for the submission rules."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

from tenderscout.facts import SourceKind, precedence
from tenderscout.methods import Passage
from tenderscout.submission.types import Cited

QUOTE_MAX = 300
RULES_MAX = 6
# Sentence ends: after . ! ? or a closing quote, before a capital, unless an abbreviation ends.
_SENTENCE_END = re.compile(r"(?<=[.!?”\"])\s+(?=[A-Z“\"(\[])")
_ABBREVIATIONS = (
    "P.O.",
    "No.",
    "Nos.",
    "Ltd.",
    "Co.",
    "St.",
    "Rd.",
    "Mr.",
    "Mrs.",
    "Ms.",
    "Dr.",
)
_PARAGRAPH = re.compile(r"\n\s*\n")

type Value = Callable[[re.Match[str]], str | None]


@dataclass(frozen=True)
class Sentence:
    text: str
    passage: Passage

    def cite(self, value: str | None = None) -> Cited:
        quote = self.text[:QUOTE_MAX]
        return Cited(
            " ".join((value or quote).split()),
            quote,
            self.passage.source,
            self.passage.page,
            self.passage.document_id,
        )


def sentences(passages: Iterable[Passage]) -> Iterator[Sentence]:
    """Every sentence of the passages that are read, strongest source first. Standard template
    text is never read: PPRA's instructions describe paper tenders even on e-GP."""
    read = [p for p in passages if p.source is not SourceKind.TEMPLATE]
    read.sort(key=lambda p: (precedence("submission", p.source), p.page or 0))
    for passage in read:
        for paragraph in _PARAGRAPH.split(passage.text):
            for sentence in _split(" ".join(paragraph.split())):
                if sentence:
                    yield Sentence(sentence, passage)


def _split(text: str) -> Iterator[str]:
    start = 0
    for end in _SENTENCE_END.finditer(text):
        if text[: end.start()].endswith(_ABBREVIATIONS):
            continue
        yield text[start : end.start()]
        start = end.end()
    yield text[start:]


def first(found: Iterable[Sentence], pattern: re.Pattern[str]) -> Sentence | None:
    return next((s for s in found if pattern.search(s.text)), None)


def first_cite(found: Iterable[Sentence], pattern: re.Pattern[str]) -> Cited | None:
    sentence = first(found, pattern)
    return sentence.cite() if sentence else None


def first_value(
    found: Iterable[Sentence], pattern: re.Pattern[str], value: Value
) -> Cited | None:
    """The first sentence where `pattern` gives a value, cited with that value."""
    for sentence in found:
        match = pattern.search(sentence.text)
        if match and (text := value(match)):
            return sentence.cite(text)
    return None


def every(found: Iterable[Sentence], pattern: re.Pattern[str]) -> list[Cited]:
    """Each different sentence with the words, at most `RULES_MAX`."""
    cited: dict[str, Cited] = {}
    for sentence in found:
        if len(sentence.text) > QUOTE_MAX:  # a table or a list of contents, not a rule
            continue
        if pattern.search(sentence.text) and sentence.text not in cited:
            cited[sentence.text] = sentence.cite()
    return list(cited.values())[:RULES_MAX]
