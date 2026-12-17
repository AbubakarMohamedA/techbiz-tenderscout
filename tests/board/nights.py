"""Made-up nights and tenders for the Deadline Board (FR-044)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from tenderscout.db.models import (
    AuditLog,
    CrawlRun,
    EligibilityAssessment,
    Notification,
    ProcessingLedger,
    ProcuringEntity,
    TenderDecision,
    TenderScore,
)
from tests.db.factories import make_tender
from tests.notify.conftest import TEAM

TONIGHT = "2026-12-17 02:00"  # a Thursday
MIDNIGHT = "2026-12-17 00:00"
EMAIL, TELEGRAM = "DEADLINE_BOARD_EMAIL", "DEADLINE_BOARD_TELEGRAM"


def at(text: str) -> datetime:
    """A time in Nairobi."""
    return datetime.fromisoformat(text).replace(tzinfo=ZoneInfo("Africa/Nairobi"))


def ran(portal: str, status: str = "SUCCEEDED", started: str = MIDNIGHT) -> None:
    begun = at(started)
    ended = None if status == "RUNNING" else begun + timedelta(minutes=30)
    CrawlRun.objects.create(
        portal=portal, mode="MAIN", started_at=begun, finished_at=ended, status=status
    )


def both_read(started: str = MIDNIGHT) -> None:
    ran("PPIP", started=started)
    ran("EGP", started=started)


def found(
    ref: str, closes: str | None, *, entity: str | None = None, **values: Any
) -> Any:
    """A software tender the bot knows since last week and has not evaluated yet."""
    if entity:
        values["pe"], _ = ProcuringEntity.objects.get_or_create(
            name=entity, name_normalised=entity.upper()
        )
    known = {
        "title": f"System of {ref}",
        "tender_ref": ref,
        "is_software": True,
        "method_code": "OPEN",
        "closing_at": at(closes) if closes else None,
        "first_seen_at": at("2026-12-10 01:00"),
    }
    return make_tender(**(known | values))


def evaluated(tender: Any, version: int = 1, when: str = MIDNIGHT) -> None:
    """In the read-once ledger: its pipeline has started."""
    ProcessingLedger.objects.update_or_create(
        tender=tender,
        defaults={
            "fingerprint": f"{version:064x}",
            "first_evaluated_at": at(when),
            "last_evaluated_at": at(when),
            "evaluations": version,
        },
    )


def judged(tender: Any, verdict: str = "ELIGIBLE") -> None:
    EligibilityAssessment.objects.create(tender=tender, verdict=verdict)


def told(tender: Any, version: int = 1, status: str = "SENT") -> None:
    """Its own e-mail and Telegram alert went out (or ended in `status`)."""
    receivers = (
        ("email", TEAM, "TENDER_EMAIL"),
        ("telegram", "OWNER", "TENDER_TELEGRAM"),
    )
    for channel, recipient, template in receivers:
        Notification.objects.create(
            tender_id=tender.pk,
            channel=channel,
            recipient=recipient,
            template=template,
            status=status,
            payload={"pack_version": version},
        )


def finished(
    ref: str, closes: str | None, *, verdict: str = "ELIGIBLE", **values: Any
) -> Any:
    """Evaluated, judged and told: nothing of it is left to do."""
    tender = found(ref, closes, **values)
    evaluated(tender)
    judged(tender, verdict)
    told(tender)
    return tender


def decided(tender: Any, decision: str, by: str = "OWNER") -> None:
    TenderDecision.objects.create(tender=tender, decision=decision, decided_by=by)


def scored(
    tender: Any, score: float, mandatory: str = "PASS", lot: str = "ALL"
) -> None:
    TenderScore.objects.create(
        tender=tender,
        computed_at=at(MIDNIGHT),
        lot=lot,
        mandatory_status=mandatory,
        technical_estimate=score,
        breakdown={},
    )


def changed(tender: Any) -> None:
    """The read-once ledger saw a change."""
    AuditLog.objects.create(
        actor="SYSTEM",
        action="DECISION",
        entity="processing_ledger",
        entity_id=str(tender.pk),
        details={"portal": "PPIP", "seen": "CHANGED", "changes": []},
    )


def boards(template: str = EMAIL) -> list[Notification]:
    return list(Notification.objects.filter(template=template).order_by("id"))
