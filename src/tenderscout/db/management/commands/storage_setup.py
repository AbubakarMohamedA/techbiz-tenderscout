"""Prepare the bucket at deployment: versioning and retention (§16, ADR 0053).

manage.py storage_setup            the bucket must exist (production: an admin made it)
manage.py storage_setup --create   make it when missing (staging, whose S3 server is ours)
"""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from tenderscout.ops import storage_setup


class Command(BaseCommand):
    help = "Switch on versioning and the retention rules of the bucket."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--create", action="store_true")

    def handle(self, *_args: Any, create: bool, **_: Any) -> None:
        try:
            client, bucket = storage_setup.client_and_bucket()
            for line in storage_setup.prepare(client, bucket, create=create):
                self.stdout.write(line)
        except storage_setup.StorageSetupError as error:
            raise CommandError(str(error)) from error
