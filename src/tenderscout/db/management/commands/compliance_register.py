"""`manage.py compliance_register`: show the register, and load its first values once (FR-026,
README §3). Changes after that are made with /comply."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management import BaseCommand, CommandError

from tenderscout.compliance import NotClear, import_seed, list_items

ROLES = ("OWNER", "COMPLIANCE_OFFICER")


class Command(BaseCommand):
    help = "The Compliance Register: what we hold, until when, and our figures."

    def add_arguments(self, parser: ArgumentParser) -> None:
        actions = parser.add_subparsers(dest="action", required=True)
        actions.add_parser("show", help="print every item (private data)")
        load = actions.add_parser(
            "import", help="load compliance_status.yaml, then delete the file"
        )
        load.add_argument("file", type=Path)
        load.add_argument("--by", choices=ROLES, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        if options["action"] == "show":
            self.stdout.write(list_items())
            return
        try:
            count = import_seed(options["file"], actor=options["by"])
        except NotClear as error:
            raise CommandError(f"Nothing was loaded: {error}") from error
        self.stdout.write(f"{count} items loaded; {options['file']} was deleted.")
