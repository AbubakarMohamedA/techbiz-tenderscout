"""The System Admin's copy of every system alert, by e-mail (§17.2), and the job that checks and
sends."""

from __future__ import annotations

import smtplib
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from django.conf import settings as django_settings
from django.core import mail
from django.core.mail.backends.locmem import EmailBackend
from django.utils import timezone

from common.app_config_models import RoleRecipients
from common.env_reader import ConfigError
from common.mail import check_receivers
from config.celery import app
from tenderscout.db.models import AuditLog, Notification
from tenderscout.monitoring import checks
from tenderscout.monitoring.alerts import raise_alert
from tenderscout.monitoring.email import send_alert_emails
from tenderscout.notify.receivers import everyone, receivers, system_admins
from tenderscout.tasks import monitoring
from tenderscout.telegram.outbox import deliver_waiting
from tests.board.conftest import Clock
from tests.monitoring.nights import all_well, raised, read
from tests.notify.conftest import TEAM, Configure
from tests.telegram.fake_api import OWNER, FakeApi

pytestmark = [
    pytest.mark.fr("FR-047"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("both_on", "redis_client", "morning"),
]

ADMIN = "admin@example.invalid"
HALTED = {"portal": "EGP", "reason": "CAPTCHA: on /tender"}

type Refuse = Callable[[Exception | None], None]


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Refuse:
    """`server(error)`: the mail server fails like this from now on; None: it works again."""
    deliver = EmailBackend.send_messages
    now: list[Exception | None] = [None]

    def send_messages(backend: Any, messages: list[Any]) -> int:
        if now[0]:
            raise now[0]
        return int(deliver(backend, messages))

    monkeypatch.setattr(EmailBackend, "send_messages", send_messages)
    return lambda error: now.__setitem__(0, error)


def with_admin(settings: Any, *addresses: str) -> None:
    """Fills the SYSTEM_ADMIN role of config/settings.yaml."""
    config = settings.TENDERSCOUT_CONFIG
    roles = dict(config.settings.recipients.roles)
    roles["SYSTEM_ADMIN"] = RoleRecipients(
        verdicts=[], deadline_board=False, emails=list(addresses)
    )
    recipients = config.settings.recipients.model_copy(update={"roles": roles})
    changed = config.settings.model_copy(update={"recipients": recipients})
    settings.TENDERSCOUT_CONFIG = type(config)(
        keywords=config.keywords, methods=config.methods, settings=changed
    )


def test_an_alert_is_mailed_once_to_the_system_admin(settings: Any) -> None:
    with_admin(settings, ADMIN)
    raise_alert("portal_halted", HALTED)
    send_alert_emails()
    send_alert_emails()
    [sent] = mail.outbox
    assert sent.to == [ADMIN]
    assert sent.subject == "[TenderScout] System alert: portal halted"
    assert sent.body.startswith("⚠ e-GP halted: CAPTCHA: on /tender.")
    row = Notification.objects.get(channel="email")
    assert (row.status, row.error) == ("SENT", None)
    assert row.provider_message_id == sent.extra_headers["Message-ID"]
    assert row.sent_at is not None
    [entry] = AuditLog.objects.filter(action="MESSAGE")
    assert entry.details == {"channel": "email", "template": "portal_halted"}
    assert Notification.objects.get(channel="telegram").status == "PENDING"


def test_the_owner_reads_the_same_words_on_telegram(api: FakeApi) -> None:
    raise_alert("portal_halted", HALTED)
    deliver_waiting(api, OWNER)
    send_alert_emails()
    assert mail.outbox[0].body.startswith(api.texts[0])


def test_without_an_address_of_its_own_the_alert_goes_to_alert_emails() -> None:
    assert system_admins() == [TEAM]
    raise_alert("portal_halted", HALTED)
    send_alert_emails()
    assert mail.outbox[0].to == [TEAM]


def test_the_system_admin_gets_no_tender_emails(settings: Any) -> None:
    """Their address must not switch off the team's mailbox either."""
    with_admin(settings, ADMIN)
    assert receivers("ELIGIBLE") == everyone() == [TEAM]
    assert system_admins() == [ADMIN]


def test_roles_with_addresses_and_no_system_admin(mail_on: Configure) -> None:
    mail_on(channels=("email",), BID_MANAGER=["bm@example.invalid"])
    assert system_admins() == [TEAM]


def test_an_admin_alone_does_not_receive_the_tenders(settings: Any) -> None:
    import dataclasses

    with_admin(settings, ADMIN)
    env = settings.TENDERSCOUT_ENV
    email = dataclasses.replace(env.notify.email, alert_emails=())
    notify = dataclasses.replace(env.notify, email=email)
    with pytest.raises(ConfigError, match="ALERT_EMAILS"):
        check_receivers(
            dataclasses.replace(env, notify=notify), settings.TENDERSCOUT_CONFIG
        )


def test_with_email_off_the_alerts_wait(mail_on: Configure) -> None:
    mail_on(channels=("telegram",))
    raise_alert("portal_halted", HALTED)
    send_alert_emails()
    assert mail.outbox == []
    assert {row.status for row in raised()} == {"PENDING"}


def test_other_waiting_emails_are_left_alone() -> None:
    Notification.objects.create(
        channel="email", recipient=TEAM, template="TENDER_EMAIL", status="PENDING"
    )
    send_alert_emails()
    assert mail.outbox == []


def test_a_mail_server_that_is_down_is_tried_again(
    server: Refuse, morning: Clock
) -> None:
    raise_alert("portal_halted", HALTED)
    server(smtplib.SMTPServerDisconnected("at mail.example.invalid"))
    send_alert_emails()
    row = Notification.objects.get(channel="email")
    assert (row.status, row.error) == ("PENDING", "SMTPServerDisconnected")
    server(None)
    send_alert_emails()  # too early
    assert mail.outbox == []
    morning("2026-12-17 08:02")
    send_alert_emails()
    assert len(mail.outbox) == 1


def test_an_interrupted_alert_is_not_sent_twice() -> None:
    old = (timezone.now() - timedelta(hours=1)).isoformat()
    row = Notification.objects.create(
        channel="email",
        recipient="SYSTEM_ADMIN",
        template="portal_halted",
        status="SENDING",
        payload=HALTED | {"claimed_at": old},
    )
    send_alert_emails()
    row.refresh_from_db()
    assert (row.status, mail.outbox) == ("UNKNOWN", [])


# --- the job ------------------------------------------------------------------------------------
def test_the_job_checks_and_then_sends() -> None:
    all_well("PPIP")
    read("EGP", "2026-12-15 00:00")
    monitoring.check.apply(throw=True)
    monitoring.check.apply(throw=True)
    [sent] = mail.outbox
    assert sent.subject == "[TenderScout] System alert: portal not read"


def test_alerts_go_out_even_when_the_checks_break(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken() -> None:
        raise RuntimeError

    monkeypatch.setattr(monitoring, "run_checks", broken)
    raise_alert("portal_halted", HALTED)
    with pytest.raises(RuntimeError):
        monitoring.check.apply(throw=True)
    assert len(mail.outbox) == 1


def test_beat_starts_the_job_every_five_minutes() -> None:
    entry = django_settings.CELERY_BEAT_SCHEDULE["monitoring"]
    assert entry["task"] == "monitoring.check"
    assert entry["schedule"].minute == set(range(0, 60, 5))
    route = app.amqp.router.route({}, entry["task"])
    assert route["queue"].name == "celery"  # never behind a long crawl of its queue


def test_the_thresholds_are_the_blueprints() -> None:
    monitored = django_settings.TENDERSCOUT_CONFIG.settings.monitoring
    assert monitored.run_missed_hours == 26
    assert monitored.extraction_failure_pct == 10
    assert len(checks.CHECKS) == 5
