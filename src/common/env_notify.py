"""Notification settings (blueprint Appendix B, §14): channels, Telegram, e-mail, WhatsApp.

A channel's credentials are required only when NOTIFY_CHANNELS switches it on.
"""

from __future__ import annotations

from common.config_types import (
    EmailConfig,
    NotifyConfig,
    TelegramConfig,
    WhatsAppConfig,
)
from common.env_reader import EnvReader

CHANNELS = ("telegram", "email", "whatsapp")
TELEGRAM_ID_LIMIT = 10**15  # Telegram user and chat IDs fit in 52 bits


def _telegram(r: EnvReader, on: bool) -> TelegramConfig:
    secret = r.required_secret if on else r.secret
    owner = r.optional_integer("TELEGRAM_OWNER_USER_ID", 1, TELEGRAM_ID_LIMIT)
    if on and not r.text("TELEGRAM_OWNER_USER_ID"):
        r.problem("TELEGRAM_OWNER_USER_ID is required")
    return TelegramConfig(
        bot_token=secret("TELEGRAM_BOT_TOKEN"),
        webhook_secret=secret("TELEGRAM_WEBHOOK_SECRET"),
        owner_user_id=owner,
        fallback_group_id=r.optional_integer(
            "TELEGRAM_FALLBACK_GROUP_ID", -TELEGRAM_ID_LIMIT, -1
        ),
    )


def _email(r: EnvReader, on: bool) -> EmailConfig:
    text = r.required if on else r.text
    return EmailConfig(
        host=text("SMTP_HOST"),
        port=r.integer("SMTP_PORT", 587, 1, 65535),
        user=r.text("SMTP_USER"),
        password=r.secret("SMTP_PASSWORD"),
        sender=text("SMTP_FROM"),
        alert_emails=r.emails("ALERT_EMAILS"),
        max_mb=r.integer("EMAIL_MAX_MB", 20, 1, 100),
    )


def _whatsapp(r: EnvReader, on: bool) -> WhatsAppConfig:
    text = r.required if on else r.text
    secret = r.required_secret if on else r.secret
    return WhatsAppConfig(
        phone_number_id=text("WA_PHONE_NUMBER_ID"),
        business_account_id=text("WA_BUSINESS_ACCOUNT_ID"),
        access_token=secret("WA_ACCESS_TOKEN"),
        app_secret=secret("WA_APP_SECRET"),
        verify_token=secret("WA_VERIFY_TOKEN"),
    )


def read_notify(r: EnvReader) -> NotifyConfig:
    channels = r.subset("NOTIFY_CHANNELS", CHANNELS, "")
    return NotifyConfig(
        channels=channels,
        telegram=_telegram(r, "telegram" in channels),
        email=_email(r, "email" in channels),
        whatsapp=_whatsapp(r, "whatsapp" in channels),
    )
