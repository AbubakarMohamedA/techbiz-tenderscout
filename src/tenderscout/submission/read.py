"""How the bid must be submitted, from the tender's own words and the portal (§8.3.4, §13.7).

Word rules, no Claude call (ADR 0026): the citation is the document's own sentence. The documents
win over the portal when they name another channel, and the note says so.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import PurePosixPath

from tenderscout.facts.sources import NAMES
from tenderscout.methods import Passage
from tenderscout.submission import details
from tenderscout.submission import rules as r
from tenderscout.submission.sentences import Sentence, first, sentences
from tenderscout.submission.types import (
    Channel,
    EgpForm,
    Part,
    PortalInfo,
    Submission,
)

_PPIP_WRITTEN = "written"
# e-GP's pack: the bidding forms' folders and the envelope names e-GP shows for them.
_FORM_FOLDER = "BIDDING FORM"
_ENVELOPES_BY_FOLDER = (
    ("NON-FINANCIAL", "Non-Financial Forms"),
    ("FINANCIAL", "Financial"),
)
_SMALL_WORDS = {
    "a",
    "an",
    "and",
    "by",
    "for",
    "in",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}


def read_submission(
    passages: Iterable[Passage],
    *,
    portal: PortalInfo | None = None,
    forms: Sequence[EgpForm] = (),
) -> Submission:
    """`passages`: the tender's processed text; `forms`: e-GP's online forms from its pack."""
    portal = portal or PortalInfo()
    read = list(sentences(passages))
    found = Submission(egp_forms=list(forms))
    found.parts, found.note = _parts(read, portal)
    channels = {part.channel for part in found.parts}
    if len(channels) == 1:
        found.channel = found.parts[0].channel
    elif channels:
        found.channel = Channel.MIXED
    if Channel.PHYSICAL in channels:
        details.physical(found, read, portal)
    if Channel.EMAIL in channels:
        details.email(found, read)
    found.file_limit = details.file_limit(read)
    return found


def egp_form(
    pack_path: str, form_title: str | None, document_id: int | None = None
) -> EgpForm:
    """The form's name as e-GP shows it, and its envelope from the pack's folder."""
    folders = [part.upper() for part in PurePosixPath(pack_path).parts[:-1]]
    envelope = None
    if folders and folders[0].startswith(_FORM_FOLDER):
        envelope = next(
            (
                name
                for words, name in _ENVELOPES_BY_FOLDER
                if any(folder.startswith(words) for folder in folders[1:])
            ),
            None,
        )
    return EgpForm(_form_name(form_title), envelope, document_id)


def _form_name(title: str | None) -> str | None:
    """The name in e-GP's case: "TENDERER'S INFORMATION" → "Tenderer's Information"; "CON-1"
    stays as it is."""
    if not title or not title.strip():
        return None
    words = []
    for i, word in enumerate(title.split()):
        if any(c.isdigit() for c in word):
            words.append(word)
        elif i and word.lower() in _SMALL_WORDS:
            words.append(word.lower())
        else:
            words.append(word[:1].upper() + word[1:].lower())
    return " ".join(words)


def _parts(read: list[Sentence], portal: PortalInfo) -> tuple[list[Part], str | None]:
    """Each part of the bid with its channel, and the note when the documents overrule e-GP."""
    bids = [s for s in read if not r.NOT_A_BID.search(s.text)]
    no_electronic = first(bids, r.NO_ELECTRONIC)
    hard = next(
        (
            s
            for s in bids
            if r.HARD_COPY.search(s.text) and not r.NEGATED.search(s.text)
        ),
        None,
    )
    online = None
    if not no_electronic:
        online = first((s for s in bids if not r.NO_ELECTRONIC.search(s.text)), r.EGP)
    email = first(bids, r.EMAIL)
    whole = [s for s in bids if not r.HARD_COPY.search(s.text)]
    delivery = first(whole, r.DELIVERY)
    if delivery is None and portal.portal != "EGP":
        delivery = first(whole, r.DELIVERY_WEAK)
    physical = delivery or (no_electronic if not email else None)

    parts = []
    if online:
        parts.append(Part(Channel.EGP, "tender", online.cite()))
    if email:
        parts.append(Part(Channel.EMAIL, "tender", email.cite()))
    on_egp = portal.portal == "EGP" and not no_electronic and not physical
    if not parts and on_egp:
        parts.append(Part(Channel.EGP, "tender", None))
    paper = physical or hard
    if hard and parts:
        parts.append(Part(Channel.PHYSICAL, "hard copy", hard.cite()))
    elif paper:
        parts.append(Part(Channel.PHYSICAL, "tender", paper.cite()))
    if not parts and _PPIP_WRITTEN in portal.methods:
        parts.append(Part(Channel.PHYSICAL, "tender", None))
    return parts, _overruled(parts, portal, no_electronic)


def _overruled(
    parts: list[Part], portal: PortalInfo, no_electronic: Sentence | None
) -> str | None:
    """The note when the portal lists the tender on e-GP and the documents say otherwise."""
    if portal.portal != "EGP" or not parts:
        return None
    if any(part.channel is Channel.EGP for part in parts):
        return None
    cite = no_electronic.cite() if no_electronic else parts[0].cite
    if cite is None:
        return None
    place = NAMES[cite.source] + (f", page {cite.page}" if cite.page else "")
    return (
        f'e-GP lists the tender, but the {place} says "{cite.quote}". The documents win:'
        " do not submit on e-GP."
    )
