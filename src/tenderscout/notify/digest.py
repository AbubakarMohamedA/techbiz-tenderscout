"""The short digest of tenders with nothing to build (§9.3.1, ADR 0025): one line each, once."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from tenderscout.db.models import Notification
from tenderscout.eligibility import Verdict
from tenderscout.facts import deadlines
from tenderscout.notify.delivery import (
    CHANNEL,
    DIGEST,
    SENT,
    UNKNOWN,
    Key,
    Sent,
    Tally,
    deliver,
)
from tenderscout.notify.message import message, message_id
from tenderscout.notify.receivers import is_on, receivers
from tenderscout.notify.subject import PREFIX
from tenderscout.packs.bundle import pack_version
from tenderscout.triage import DigestLine, digest


@dataclass(frozen=True)
class Row:
    line: DigestLine
    closes: str


def send_digest() -> Sent:
    """Everything that nobody was told of yet, to those who also hear what we cannot bid for."""
    if not is_on():
        return Sent.OFF
    lines = digest()
    closes = {one.tender_id: one.text for one in deadlines(d.tender_id for d in lines)}
    rows = [Row(line, closes[line.tender_id]) for line in lines]
    tally = Tally()
    for address in receivers(Verdict.NOT_ELIGIBLE):
        interrupted = tally.unknown
        _send_new(address, rows, tally)
        if (
            tally.unknown > interrupted
        ):  # an earlier one: the tenders since then still go
            _send_new(address, rows, tally)
    tally.tell_owner()
    return tally.result


def _send_new(address: str, rows: list[Row], tally: Tally) -> None:
    known = _known(address)
    new = [row for row in rows if row.line.tender_id not in known]
    if new:
        _send(address, new, tally)


def _known(address: str) -> set[int]:
    rows = Notification.objects.filter(
        channel=CHANNEL,
        template=DIGEST,
        recipient__iexact=address,
        status__in=[SENT, UNKNOWN],
    )
    return {pk for pk in rows.values_list("tender_id", flat=True) if pk is not None}


def _send(address: str, rows: list[Row], tally: Tally) -> None:
    ids = [row.line.tender_id for row in rows]
    count = "1 tender" if len(rows) == 1 else f"{len(rows)} tenders"
    name = hashlib.sha256(repr(ids).encode()).hexdigest()[:16]
    text = "\n\n".join(
        "\n".join([f"{r.line.title} (ID {r.line.tender_id})", r.line.reason, r.closes])
        for r in rows
    )
    one = message(
        f"{PREFIX} {count} with nothing to build",
        "digest.html",
        text,
        {"Message-ID": message_id(f"digest.{name}", max(ids))},
        rows=rows,
    )
    tenders = tuple((pk, pack_version(pk)) for pk in ids)
    deliver(Key(tenders, DIGEST, address), [one], tally)
