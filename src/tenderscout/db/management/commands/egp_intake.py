"""`manage.py egp_intake <upload folder>`: e-GP manual intake (FR-080, README §3)."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from common.storage import StorageError, object_store_from_settings
from tenderscout.portals.egp.inbox import take_in_folder


class Command(BaseCommand):
    help = "Take in the e-GP tenders a person put in the upload folder"

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("folder", type=Path)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["folder"]
        if not folder.is_dir():
            raise CommandError(f"no such folder: {folder}")
        try:
            report = take_in_folder(folder, object_store_from_settings())
        except StorageError as exc:
            raise CommandError(str(exc)) from exc
        for line in report.lines:
            self.stdout.write(line)
        self.stdout.write(f"{report.taken} taken in, {report.refused} refused")
