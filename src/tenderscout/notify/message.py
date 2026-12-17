"""The e-mails themselves: one per part, all in the tender's thread (§14.5)."""

from __future__ import annotations

import email.policy
from collections.abc import Sequence
from dataclasses import dataclass
from email.utils import parseaddr
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from tenderscout.db.models import Tender
from tenderscout.notify.content import Content
from tenderscout.notify.parts import ZIP, Attachment, Document, Part, split, zip_of
from tenderscout.notify.receivers import reply_to
from tenderscout.notify.subject import PREFIX, about
from tenderscout.packs.page import render, template
from tenderscout.packs.requirements import NOTHING_READ

TEMPLATES = Path(__file__).with_name("templates")
MEGABYTE = 1_000_000  # providers count this way, or allow a little more
SPARE = 2_000  # the headers that the mail servers on the way add
MEASURED = 3  # times


@dataclass(frozen=True)
class Thread:
    """Message-IDs are made from the tender, the version and the part: an e-mail that is sent again
    after an error has the same one, so mail programs show it once."""

    tender: Tender
    version: int
    kind: str  # "full", "update" or "cancelled"
    root: str | None  # the first e-mail about the tender; None: this is it

    def id(self, part: int) -> str:
        return message_id(
            f"tender-{self.tender.pk}.v{self.version}.{self.kind}.{part}",
            int(self.tender.first_seen_at.timestamp()),
        )

    def headers(self, part: int) -> dict[str, str]:
        own, root = self.id(part), self.root or self.id(1)
        if own == root:
            return {"Message-ID": own}
        return {"Message-ID": own, "In-Reply-To": root, "References": root}


def message_id(name: str, stamp: int) -> str:
    sender = parseaddr(settings.TENDERSCOUT_ENV.notify.email.sender)[1]
    return f"<{name}.{stamp}@{sender.rpartition('@')[2]}>"


def tender_messages(  # noqa: PLR0913  (all by name)
    *,
    content: Content,
    subject: str,
    changes: list[str],
    thread: Thread,
    files: Sequence[Attachment],
    documents: Sequence[Document],
    archive: str,
) -> tuple[list[EmailMultiAlternatives], list[list[str]]]:
    """The e-mails in order, and what each one carries."""

    def first(parts: list[Part]) -> EmailMultiAlternatives:
        values = {
            "c": content,
            "changes": changes,
            "plan": [part.names for part in parts],
            "entry_row": template("entry.html", TEMPLATES),
            "nothing_read": NOTHING_READ,
        }
        text = plain(content, changes, len(parts))
        return message(subject, "tender.html", text, thread.headers(1), **values)

    def later(number: int, parts: list[Part]) -> EmailMultiAlternatives:
        title = f"Part {number} of {len(parts)} — portal documents"
        names = parts[number - 1].names
        text = "\n".join([title, about(content.tender), *names])
        return message(
            f"{PREFIX} {title} | {about(content.tender)}",
            "part.html",
            text,
            thread.headers(number),
            title=title,
            tender=content.tender,
            names=names,
        )

    # The bodies name the files of every part, so the room they leave depends on the split itself:
    # measure, split, and measure again.
    limit = settings.TENDERSCOUT_ENV.notify.email.max_mb * MEGABYTE - 2 * SPARE
    parts = [Part(tuple(files), tuple(documents))]
    for _ in range(MEASURED):
        longest = max(range(1, len(parts) + 1), key=lambda n: len(parts[n - 1].names))
        parts = split(
            files,
            documents,
            first=limit - _size(first(parts)),
            later=limit - _size(later(longest, parts)),
        )
    messages = [first(parts)]
    messages += [later(number, parts) for number in range(2, len(parts) + 1)]
    for number, (one, part) in enumerate(zip(messages, parts, strict=True), start=1):
        for file in part.files:
            one.attach(file.name, file.data, file.mime)
        if part.documents:
            which = f"_{number}of{len(parts)}" if len(parts) > 1 else ""
            one.attach(f"{archive}{which}.zip", zip_of(part.documents), ZIP)
    return messages, [part.names for part in parts]


def message(
    subject: str, page: str, text: str, headers: dict[str, str], **values: Any
) -> EmailMultiAlternatives:
    """`page` is a file in `templates/`."""
    made = EmailMultiAlternatives(
        subject=subject,
        body=text,
        from_email=settings.TENDERSCOUT_ENV.notify.email.sender,
        reply_to=reply_to(),
        headers=headers,
    )
    made.attach_alternative(render(page, folder=TEMPLATES, **values), "text/html")
    return made


def plain(content: Content, changes: list[str], parts: int) -> str:
    """The same in short, for programs that show no HTML."""
    blocks = []
    if changes:
        blocks.append(["What changed", *(f"- {one}" for one in changes)])
    blocks.append(
        [content.notice.label, content.notice.sentence, *content.reasons, content.score]
    )
    if content.by_hand:
        blocks.append(["Added by hand", content.by_hand])
    box = [f"- {one.text}" + _source(one.source) for one in content.box]
    blocks += [["How to submit", *box], ["Checklist", content.checklist.as_text()]]
    blocks += [["Estimated score", one.text, *one.raise_it] for one in content.scores]
    blocks.append(
        ["Open on the portal", *(f"{o.url} ({o.how})" for o in content.links)]
    )
    blocks.append(["Dates", *(f"{label}: {value}" for label, value in content.dates)])
    if words := content.facts.as_text():
        blocks.append([words])
    if parts > 1:
        blocks.append([f"This is part 1 of {parts}. The others follow in this thread."])
    blocks.append(
        ["All notice fields, documents and requirements are in the HTML version."]
    )
    return "\n\n".join("\n".join(block) for block in blocks)


def _source(source: str) -> str:
    return f" [{source}]" if source else ""


def _size(one: EmailMultiAlternatives) -> int:
    one.to = ["x" * 64 + "@" + "x" * 190]  # the longest address there is
    size = len(one.message(policy=email.policy.SMTP).as_bytes())
    one.to = []
    return size
