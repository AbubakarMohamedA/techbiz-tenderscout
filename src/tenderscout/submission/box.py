"""The "How to submit" box below the verdict of every tender email (§8.3.4), the printable envelope
label (§13.7 B) and the warning when an entity's tender differs from what it usually does."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from tenderscout.submission.types import Channel, Cited, Part, Submission, Usual

EAT = ZoneInfo("Africa/Nairobi")
NOT_STATED = "not stated: confirm in the tender documents"
_ONLY = re.compile(r"\bonly\b", re.IGNORECASE)

_CHANNEL = {
    Channel.EGP: "online on e-GP",
    Channel.PHYSICAL: "physical delivery in sealed envelopes (not on e-GP)",
    Channel.EMAIL: "by email (not on e-GP)",
}
_HOW = {
    Channel.EGP: "online on e-GP",
    Channel.PHYSICAL: "physically (sealed envelopes)",
    Channel.EMAIL: "by email",
    Channel.MIXED: "partly online and partly on paper",
}
EGP_REMINDER = (
    "Submit with the organisation's registered supplier account and an authorised user;"
    " finish at least 24 hours early. The bot never logs in to e-GP."
)


@dataclass(frozen=True)
class BoxLine:
    text: str
    cite: Cited | None = None


def when(at: dt.datetime) -> str:
    """Kenyan time as the emails show it: "Fri 22 Jan 2027, 10:00 EAT"."""
    local = at.astimezone(EAT)
    return f"{local:%a} {local.day} {local:%b %Y}, {local:%H:%M} EAT"


def channel_warning(
    channel: Channel | None, usual: Usual | None, *, entity: str
) -> str | None:
    """The warning when this tender is not submitted the way the entity usually asks."""
    if channel is None or usual is None or channel is usual.channel:
        return None
    return (
        f"Unusual for {entity}: {usual.tenders} of its last {usual.of} tenders were submitted"
        f" {_HOW[usual.channel]}; this one is {_HOW[channel]}."
    )


def label_text(
    submission: Submission,
    *,
    tender_ref: str | None,
    title: str | None,
    closing_at: dt.datetime | None,
) -> str:
    """The envelope label, ready to print. A tender that wants "only the tender number and title"
    gets nothing else."""
    lines = []
    if tender_ref:
        lines.append(f"TENDER NO. {tender_ref}")
    if title:
        lines.append(title.upper())
    only = any(_ONLY.search(rule.quote) for rule in submission.label_rules)
    if not only:
        if submission.label:
            lines.append(submission.label.value)
        elif closing_at:
            lines.append(f"DO NOT OPEN BEFORE {when(closing_at)}")
    return "\n".join(lines)


def how_to_submit(
    submission: Submission,
    *,
    closing_at: dt.datetime | None,
    tender_ref: str | None = None,
    title: str | None = None,
    warning: str | None = None,
) -> list[BoxLine]:
    """Channel, deadline, then e-GP's envelopes and forms, the delivery details or the email
    details, each with its citation."""
    first_cite = submission.parts[0].cite if submission.parts else None
    box = [BoxLine(f"Channel: {_channel(submission)}", first_cite)]
    if warning := warning or submission.warning:
        box.append(BoxLine(warning))
    if submission.note:
        box.append(BoxLine(f"Note: {submission.note}"))
    deadline = when(closing_at) if closing_at else "not known: confirm on the portal"
    box.append(BoxLine(f"Deadline: {deadline}"))
    channels = {part.channel for part in submission.parts}
    if Channel.EGP in channels:
        box += _egp(submission)
    if Channel.PHYSICAL in channels:
        box += _physical(submission, tender_ref, title, closing_at)
    if Channel.EMAIL in channels:
        box += _email(submission)
    if submission.file_limit:
        box.append(_cited("File size", submission.file_limit))
    return box


def _channel(submission: Submission) -> str:
    if submission.channel is None:
        return NOT_STATED
    if submission.channel is Channel.MIXED:
        return "mixed: " + " + ".join(_part(part) for part in submission.parts)
    return _CHANNEL[submission.channel]


def _part(part: Part) -> str:
    if part.channel is Channel.PHYSICAL:
        return (
            f"{part.what} delivered" if part.what != "tender" else "physical delivery"
        )
    return _HOW[part.channel]


def _egp(submission: Submission) -> list[BoxLine]:
    envelopes = submission.egp_envelopes()
    lines = [
        BoxLine(f"{envelope}: {'; '.join(names)}")
        for envelope, names in envelopes.items()
    ]
    if not lines:
        lines.append(BoxLine("Envelopes and forms: confirm on e-GP"))
    lines.append(BoxLine(EGP_REMINDER))
    return lines


def _physical(
    submission: Submission,
    tender_ref: str | None,
    title: str | None,
    closing_at: dt.datetime | None,
) -> list[BoxLine]:
    venue = submission.venue
    lines = [
        _cited("Deliver to", venue) if venue else BoxLine(f"Deliver to: {NOT_STATED}")
    ]
    if submission.copies:
        lines.append(_cited("Copies", submission.copies))
    lines += [
        BoxLine(f"Envelopes: {rule.quote}", rule) for rule in submission.envelope_rules
    ]
    label = label_text(
        submission, tender_ref=tender_ref, title=title, closing_at=closing_at
    )
    if label:
        rules = submission.label_rules
        cite = submission.label or (rules[0] if rules else None)
        lines.append(BoxLine(f"Label: {label.replace(chr(10), ' / ')}", cite))
    if submission.soft_copy:
        lines.append(
            BoxLine(f"Soft copy: {submission.soft_copy.quote}", submission.soft_copy)
        )
    lines += [
        BoxLine(f"Format: {rule.quote}", rule) for rule in submission.format_rules
    ]
    if submission.opening_venue:
        lines.append(_cited("Opening", submission.opening_venue))
    return lines


def _email(submission: Submission) -> list[BoxLine]:
    email = submission.email
    lines = [_cited("Email to", email) if email else BoxLine(f"Email to: {NOT_STATED}")]
    if submission.email_subject:
        lines.append(_cited("Subject", submission.email_subject))
    return lines


def _cited(name: str, cited: Cited) -> BoxLine:
    return BoxLine(f"{name}: {cited.value}", cited)
