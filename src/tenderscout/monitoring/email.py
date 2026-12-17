"""The System Admin's copies of the system alerts, by e-mail (§17.2)."""

from __future__ import annotations

import smtplib

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

from tenderscout.db.models import Notification
from tenderscout.monitoring.alerts import SYSTEM_ADMIN, TITLES, words
from tenderscout.notify.delivery import CHANNEL
from tenderscout.notify.message import message_id
from tenderscout.notify.receivers import is_on, system_admins
from tenderscout.notify.subject import PREFIX
from tenderscout.notify.waiting import Outbox, send_waiting


def send_alert_emails() -> None:
    """What waits for the System Admin. With e-mail off it goes on waiting."""
    if not is_on():
        return
    rows = Notification.objects.filter(channel=CHANNEL, recipient=SYSTEM_ADMIN)
    send_waiting(Outbox(rows, _send, (smtplib.SMTPException, OSError)))


def _send(row: Notification) -> str:
    title = TITLES.get(str(row.template), "message")
    own_id = message_id(f"alert-{row.pk}", int(timezone.now().timestamp()))
    EmailMessage(
        subject=f"{PREFIX} System alert: {title}",
        body=f"{words(row)}\n\nEnvironment: {settings.TENDERSCOUT_ENV.app_env}\n",
        from_email=settings.TENDERSCOUT_ENV.notify.email.sender,
        to=system_admins(),
        headers={"Message-ID": own_id},
    ).send(using="default")
    return own_id
