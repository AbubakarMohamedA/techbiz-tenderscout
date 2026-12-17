"""The commands of §14.3: which code carries out each one, and which part of the build brings the
others. Whoever builds one of those moves it from `LATER` to `commands`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from tenderscout.checklists import press as press_answer
from tenderscout.classify import promote
from tenderscout.compliance import comply, staff
from tenderscout.telegram import decisions, details, files, lists, stats, system
from tenderscout.telegram.lookup import Run, find, on_tender
from tenderscout.telegram.messages import Message, say

OWNER = "OWNER"  # the role that the registers and the audit log record
OLD_BUTTON = "Nothing was changed: this button is out of date."

# Command -> the FR that builds it.
LATER = {
    "deadlines": "FR-044",
    "outcome": "FR-066",
    "registrations": "FR-056",
    "registered": "FR-056",
    "rfqtargets": "FR-039",
    "framework": "FR-056",
    "regcheck": "FR-040",
    "pewebsite": "FR-040",
    "ask": "FR-058",
    "submitted": "FR-062",
    "clarify": "FR-063",
    "clashes": "FR-064",
    "training": "FR-023",
    "ack": "FR-062",
    "audit": "FR-069",
    "library": "FR-053",
    "fullcheck": "FR-042",
    "buyers": "FR-041",
    "link": "FR-060",
}
INSTEAD = {"deadlines": " Until then /open lists the tenders by closing date."}

_DECISIONS = {"pursue": "PURSUE", "skip": "SKIP", "watch": "WATCH"}


@dataclass(frozen=True)
class Command:
    about: str  # for Telegram's own list of commands, and /help
    run: Run
    form: str = ""  # what follows the command


def commands(build_progress: Callable[[], str], intake: Run) -> dict[str, Command]:
    """Every command that works now, in the order of the help."""
    return {
        "today": Command("Software tenders found today", lists.today),
        "open": Command("Open software tenders by closing date", lists.open_tenders),
        "top": Command("Open tenders by estimated score", lists.top),
        "tender": Command(
            "One tender: card, requirements, checklist",
            on_tender(details.tender, "/tender <id or reference>", whole=True),
            "<id or reference>",
        ),
        "gaps": Command(
            "What we lack for a tender", on_tender(details.gaps, "/gaps <id>"), "<id>"
        ),
        "pack": Command(
            "The latest draft and requirement list",
            on_tender(files.pack, "/pack <id>"),
            "<id>",
        ),
        "pursue": Command(
            "We bid for it",
            on_tender(decisions.pursue, "/pursue <id> [note]"),
            "<id> [note]",
        ),
        "skip": Command(
            "We leave it",
            on_tender(decisions.skip, "/skip <id> <reason>"),
            "<id> <reason>",
        ),
        "watch": Command(
            "Keep an eye on it", on_tender(decisions.watch, "/watch <id>"), "<id>"
        ),
        "email": Command(
            "Send the tender's e-mail now",
            on_tender(system.email, "/email <id>"),
            "<id>",
        ),
        "promote": Command(
            "Take a possible software tender",
            lambda text: say(promote(f"/promote {text}", actor=OWNER)),
            "<id>",
        ),
        "intake": Command(
            "Give e-GP files by hand", intake, "<reference> [id:<Tender ID>]"
        ),
        "comply": Command(
            "Compliance Register: list or set",
            lambda text: say(comply(f"/comply {text}", actor=OWNER)),
            "[<item> true|false [date]]",
        ),
        "staff": Command(
            "Staff role profiles: list or set",
            lambda text: say(staff(f"/staff {text}", actor=OWNER)),
            "[<code> ...]",
        ),
        "checklist": Command(
            "A method's checklist, to answer", details.checklist, "<method>"
        ),
        "stats": Command("Earlier awards and prices", stats.stats, "<word or entity>"),
        "status": Command("Runs, queues, Claude and messages", system.status),
        "rerun": Command("Read a portal now", system.rerun, "ppip|egp"),
        "buildprogress": Command(
            "How far the bot is built", lambda _: say(build_progress())
        ),
    }


def help_text(known: dict[str, Command]) -> str:
    lines = ["TenderScout. It can now:"]
    for name, command in known.items():
        form = f" {command.form}" if command.form else ""
        lines.append(f"/{name}{form} - {command.about}")
    return "\n".join([*lines, "/help - show this message"])


def later(name: str) -> str:
    return (
        f"/{name} is not built yet: it comes with {LATER[name]}.{INSTEAD.get(name, '')}"
    )


def press(data: str) -> list[Message]:
    """What a button says: an answer to a checklist question, or something about a tender."""
    if data.startswith(("c0:", "c1:")):
        return say(press_answer(data, actor=OWNER))
    action, _, number = data.partition(":")
    found = find(number) if number.isdigit() else []
    if action not in (*_DECISIONS, "pack") or not found:
        return say(OLD_BUTTON)
    if action == "pack":
        return files.pack(found[0], "")
    return decisions.press(found[0], _DECISIONS[action])
