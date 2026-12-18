"""Checks the encryption of our private data, or moves it to a new key (§16, ADR 0052).

manage.py data_encryption check    everything is sealed with the first key of DATA_ENCRYPTION_KEY
manage.py data_encryption rotate   seal everything again with the first key
"""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from common.crypto import EncryptionError
from tenderscout.db.sealing import problems, seal_again


class Command(BaseCommand):
    help = "Check the encryption of our private data, or move it to a new key."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("action", choices=("check", "rotate"))

    def handle(self, *_args: Any, action: str, **_options: Any) -> None:
        try:
            if action == "rotate":
                self.stdout.write(f"Sealed with the new key: {seal_again()}")
            found = problems()
        except EncryptionError as error:
            raise CommandError(str(error)) from error
        if found:
            raise CommandError("\n".join(found))
        self.stdout.write("All private data is encrypted with the first key.")
