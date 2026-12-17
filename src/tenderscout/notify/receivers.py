"""Who receives which verdict (§2.3, open decision D1): the roles of config/settings.yaml. While no
role has an address, the mailbox of ALERT_EMAILS receives everything (ADR 0038)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from django.conf import settings

from common.app_config_models import RoleRecipients

BID_MANAGER = "BID_MANAGER"


def is_on() -> bool:
    return "email" in settings.TENDERSCOUT_ENV.notify.channels


def receivers(verdict: str) -> list[str]:
    if not _any_role():
        return everyone()
    return _once(
        a for r in _roles().values() if verdict in r.verdicts for a in r.emails
    )


def everyone() -> list[str]:
    if not _any_role():
        return _once(settings.TENDERSCOUT_ENV.notify.email.alert_emails)
    return _once(a for role in _roles().values() for a in role.emails)


def board_receivers() -> list[str]:
    """Who gets the Deadline Board (§14.7)."""
    if not _any_role():
        return everyone()
    return _once(a for r in _roles().values() if r.deadline_board for a in r.emails)


def reply_to() -> list[str]:
    """Replies go to the Bid Manager (§14.1)."""
    role = _roles().get(BID_MANAGER)
    return _once(role.emails) if role else []


def _roles() -> Mapping[Any, RoleRecipients]:
    roles: Mapping[Any, RoleRecipients] = (
        settings.TENDERSCOUT_CONFIG.settings.recipients.roles
    )
    return roles


def _any_role() -> bool:
    return any(role.emails for role in _roles().values())


def _once(addresses: Iterable[str]) -> list[str]:
    """Two roles may share a mailbox, in other letters."""
    found: dict[str, str] = {}
    for address in addresses:
        found.setdefault(address.casefold(), address)
    return list(found.values())
