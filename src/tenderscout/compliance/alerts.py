"""What the register tells the owner and the Compliance Officer (§12.3): an item is about to run
out, an item has no date, a tender we pursue closes after an item runs out.

The messages are PENDING rows in `notification`, with the item and the words sealed (ADR 0052); the
Telegram (FR-043) and e-mail (FR-032) senders deliver them. The rows already written also say what was told, so no message is repeated.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from datetime import date
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from tenderscout.compliance.items import FRESH_MONTHS, item_of, runs_out
from tenderscout.db.models import ComplianceItem, Notification, Tender, TenderDecision
from tenderscout.db.private import private
from tenderscout.facts import alert_dates

EXPIRY, DATE_MISSING, TENDER_GAP = (
    "compliance_expiry",
    "compliance_date_missing",
    "compliance_tender_gap",
)
RECIPIENTS = (("telegram", "OWNER"), ("email", "COMPLIANCE_OFFICER"))


@transaction.atomic
def check_register(today: date | None = None) -> None:
    """The nightly check (§8.1, 23:30)."""
    today = today or timezone.localdate()
    rows = _held()
    for row in rows:
        _tell_expiry(row, today)
    _ask_for_dates(rows, today)
    check_pursued_tenders(today, rows)


@transaction.atomic
def check_pursued_tenders(
    today: date | None = None, rows: Sequence[ComplianceItem] | None = None
) -> None:
    """Tell at once when a tender we pursue closes after an item runs out. Called for every change
    of the register; whoever records a PURSUE decision or a new closing date calls it too."""
    today = today or timezone.localdate()
    dated = [(r, runs_out(r)) for r in (_held() if rows is None else rows) if r.held]
    for tender, closes in _pursued(today):
        for row, last_day in dated:
            if last_day and last_day < closes:
                _tell_gap(row, last_day, tender, closes)


def _held() -> list[ComplianceItem]:
    """The items we hold, locked: two checks at once would tell everything twice."""
    rows = ComplianceItem.objects.select_for_update().order_by("key")
    return [row for row in rows if row.held]


def _tell_expiry(row: ComplianceItem, today: date) -> None:
    last_day = runs_out(row)
    if last_day is None or last_day < today:
        return
    left = (last_day - today).days
    steps = settings.TENDERSCOUT_CONFIG.settings.reminders.register_days_before
    reached = [days for days in steps if left <= days]
    if not reached:
        return
    # Only the nearest step: after missed nights one message is enough.
    about = {"key": row.key, "runs_out": last_day.isoformat()}
    step = {"days_before": min(reached)}
    when = {0: "today", 1: "in 1 day"}.get(left, f"in {left} days")
    if item_of(row.key).dated_by_issue:
        text = (
            f"{row.key} is {FRESH_MONTHS} months old on {_day(last_day)}, {when}. Request a "
            f"fresh copy, then send /comply {row.key} true <issue date>."
        )
    else:
        text = (
            f"{row.key} runs out on {_day(last_day)}, {when}. Renew it, then send "
            f"/comply {row.key} true <new date>."
        )
    _tell_once(EXPIRY, about | step, text)


def _ask_for_dates(rows: Iterable[ComplianceItem], today: date) -> None:
    """One message a night at most, with every item not yet asked about this month."""
    month = f"{today:%Y-%m}"
    earlier = Notification.objects.filter(template=DATE_MISSING, payload__month=month)
    asked = {
        key for payload in earlier.values_list("payload", flat=True) for key in payload["keys"]
    }  # fmt: skip
    missing = [r for r in rows if r.key not in asked and _date_is_wanted(r, today)]
    if not missing:
        return
    text = "\n".join(_question(row.key) for row in missing)
    _tell(DATE_MISSING, {"keys": [r.key for r in missing], "month": month}, text)


def _date_is_wanted(row: ComplianceItem, today: date) -> bool:
    after_days = item_of(row.key).prompt_after_days
    if after_days is None or runs_out(row) is not None:
        return False
    if after_days == 0 or row.updated_at is None:
        return True
    return (today - timezone.localdate(row.updated_at)).days > after_days


def _question(key: str) -> str:
    if item_of(key).dated_by_issue:
        return f"When was {key} issued? Add the issue date for automatic reminders."
    return f"Is {key} still valid? Add the valid-until date for automatic reminders."


def _pursued(today: date) -> Iterator[tuple[Tender, date]]:
    """Open tenders whose newest decision is PURSUE, with the day they close."""
    newest = TenderDecision.objects.order_by("tender_id", "-decided_at", "-id")
    decisions = newest.distinct("tender_id").values_list("tender_id", "decision")
    wanted = [tender_id for tender_id, decision in decisions if decision == "PURSUE"]
    tenders = Tender.objects.filter(status="OPEN").in_bulk(wanted)
    for tender_id, at in sorted(alert_dates(tenders).items()):
        closes = timezone.localdate(at)
        if closes >= today:
            yield tenders[tender_id], closes


def _tell_gap(
    row: ComplianceItem, last_day: date, tender: Tender, closes: date
) -> None:
    about = {
        "key": row.key,
        "runs_out": last_day.isoformat(),
        "closes": closes.isoformat(),
    }
    if item_of(row.key).dated_by_issue:
        problem = f"{row.key} will then be more than {FRESH_MONTHS} months old"
        remedy = "Request a fresh copy"
    else:
        problem = f"{row.key} runs out on {_day(last_day)}"
        remedy = "Renew it"
    text = (
        f"{tender.tender_ref or tender.title} closes on {_day(closes)}, but {problem}. "
        f"{remedy} before the tender closes."
    )
    _tell_once(TENDER_GAP, about, text, tender_id=tender.pk)


def _tell_once(
    template: str, about: dict[str, Any], text: str, *, tender_id: int | None = None
) -> None:
    earlier = Notification.objects.filter(template=template, tender_id=tender_id)
    # Sealed values cannot be compared in SQL.
    told = earlier.values_list("payload", flat=True)
    if not any(about.items() <= (payload or {}).items() for payload in told):
        _tell(template, about, text, tender_id=tender_id)


def _tell(
    template: str, about: dict[str, Any], text: str, *, tender_id: int | None = None
) -> None:
    Notification.objects.bulk_create(
        Notification(
            channel=channel,
            recipient=recipient,
            template=template,
            payload=_sealed({"text": text} | about),
            status="PENDING",
            tender_id=tender_id,
        )
        for channel, recipient in RECIPIENTS
    )


def _sealed(payload: dict[str, Any]) -> dict[str, Any]:
    """Everything but `month`, which is searched, and `days_before`."""
    return {
        name: private(value)
        if name != "month" and isinstance(value, str | list)
        else value
        for name, value in payload.items()
    }


def _day(day: date) -> str:
    return f"{day:%d/%m/%Y}"
