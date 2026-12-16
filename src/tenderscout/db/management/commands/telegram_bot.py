"""`manage.py telegram_bot`: run the owner's private Telegram bot (§14.3, ADR 0050)."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management import BaseCommand, CommandError

from tenderscout.telegram.api import TelegramApi, TelegramError
from tenderscout.telegram.bot import Bot, find_owner

REGISTER = Path(__file__).resolve().parents[5] / "docs" / "FR_REGISTER.md"


class Command(BaseCommand):
    help = "The owner's private Telegram bot. Stop it with Ctrl+C."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--find-owner",
            action="store_true",
            help="show a link, and print the Telegram user ID of whoever opens it",
        )
        parser.add_argument(
            "--register",
            type=Path,
            action="append",
            help="an FR register to report from; may be given more than once",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        config = settings.TENDERSCOUT_ENV.notify.telegram
        if not config.bot_token:
            raise CommandError("TELEGRAM_BOT_TOKEN_FILE is not set")
        api = TelegramApi(config.bot_token)
        try:
            if options["find_owner"]:
                self.stdout.write(str(find_owner(api, self.stderr.write)))
                return
            if config.owner_user_id is None:
                raise CommandError("TELEGRAM_OWNER_USER_ID is not set")
            Bot(api, config.owner_user_id, options["register"] or [REGISTER]).run()
        except (TelegramError, TimeoutError) as error:
            raise CommandError(str(error)) from None
