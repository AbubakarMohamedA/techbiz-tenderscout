"""The job behind the system alerts (§17.2, ADR 0041)."""

from __future__ import annotations

from celery import shared_task

from tenderscout.monitoring.checks import run_checks
from tenderscout.monitoring.email import send_alert_emails


@shared_task(name="monitoring.check")
def check() -> None:
    """Beat sends this every five minutes. The owner's copies are sent by the Telegram bot."""
    try:
        run_checks()
    finally:
        send_alert_emails()
