"""The mail server of the SMTP_* variables as Django's MAILERS setting, and the start-up check that
somebody receives the e-mails (blueprint §14.1, ADR 0038)."""

from __future__ import annotations

from typing import Any

from common.app_config import AppConfig
from common.config_types import EmailConfig, EnvSettings
from common.env_reader import ConfigError

TIMEOUT_S = 60
IMPLICIT_TLS_PORT = 465
# A catch-all such as Mailpit on this machine has no certificate, and nothing leaves the machine.
LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})


def mailers(email: EmailConfig) -> dict[str, dict[str, Any]]:
    """TLS is not a setting: every server but one on this machine is spoken to over TLS."""
    implicit = email.port == IMPLICIT_TLS_PORT
    return {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": email.host or "localhost",
                "port": email.port,
                "username": email.user,
                "password": email.password,
                "use_ssl": implicit,
                "use_tls": not implicit and email.host not in LOOPBACK,
                "timeout": TIMEOUT_S,
            },
        }
    }


def check_receivers(env: EnvSettings, config: AppConfig) -> None:
    notify = env.notify
    roles = config.settings.recipients.roles.values()
    if "email" not in notify.channels or notify.email.alert_emails:
        return
    if not any(role.emails for role in roles if role.hears_of_tenders):
        raise ConfigError(
            [
                "ALERT_EMAILS is required: e-mail is on and no role in settings.yaml that hears of"
                " tenders has an address"
            ]
        )
