"""The e-mail channel switched on with made-up addresses. Django's test runner keeps every e-mail
in `mail.outbox`: nothing leaves the machine."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from typing import Any

import pytest

from tests.packs.conftest import notice_html, store
from tests.storage.conftest import s3

__all__ = ["notice_html", "s3", "store"]
TEAM = "bids@example.invalid"

type Configure = Callable[..., None]


@pytest.fixture
def mail_on(settings: Any, notice_html: list[str]) -> Configure:
    """Switches the channel on. Call it again for another limit, other receivers or no channel;
    a role's name with addresses fills that role's list."""

    def configure(
        *to: str,
        max_mb: int = 20,
        channels: tuple[str, ...] = ("email",),
        **roles: list[str],
    ) -> None:
        env = settings.TENDERSCOUT_ENV
        email = dataclasses.replace(
            env.notify.email,
            host="127.0.0.1",
            sender="TenderScout <bot@example.invalid>",
            alert_emails=to or (TEAM,),
            max_mb=max_mb,
        )
        notify = dataclasses.replace(env.notify, channels=channels, email=email)
        settings.TENDERSCOUT_ENV = dataclasses.replace(env, notify=notify)
        settings.TENDERSCOUT_CONFIG = _with_roles(settings.TENDERSCOUT_CONFIG, roles)

    configure()
    return configure


def _with_roles(config: Any, emails: dict[str, list[str]]) -> Any:
    recipients = config.settings.recipients
    roles = {
        name: role.model_copy(update={"emails": emails.get(name, [])})
        for name, role in recipients.roles.items()
    }
    filled = recipients.model_copy(update={"roles": roles})
    changed = config.settings.model_copy(update={"recipients": filled})
    return dataclasses.replace(config, settings=changed)
