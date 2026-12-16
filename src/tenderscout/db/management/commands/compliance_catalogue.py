"""`manage.py compliance_catalogue`: load, refresh, show and export the catalogue (FR-024, README §3)."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management import BaseCommand, CommandError

from common.app_config_models import METHOD_CODES
from tenderscout.catalogue import (
    Catalogue,
    latest,
    load_sample,
    refresh,
    set_lead_time,
)
from tenderscout.catalogue.xlsx import write_xlsx
from tenderscout.db.choices import CATALOGUE_LEVELS


class Command(BaseCommand):
    help = (
        "The Compliance Catalogue: what software tenders ask of the firm and its staff."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        actions = parser.add_subparsers(dest="action", required=True)
        actions.add_parser("load", help="version 1, from the 21 analysed tenders")
        actions.add_parser("refresh", help="count again with the learned tenders")
        show = actions.add_parser("show", help="print the newest version")
        show.add_argument("--method", choices=METHOD_CODES)
        show.add_argument("--level", choices=CATALOGUE_LEVELS)
        export = actions.add_parser("export", help="write it as an Excel file")
        export.add_argument("file", type=Path)
        lead_time = actions.add_parser("lead-time", help="fill in a usual lead time")
        lead_time.add_argument("key")
        lead_time.add_argument("text")
        lead_time.add_argument("--by", required=True, help="a role, not a name")

    def handle(self, *args: Any, **options: Any) -> None:
        match options["action"]:
            case "load":
                load_sample()
                self.stdout.write(_newest().title)
            case "refresh":
                refresh()
                self.stdout.write(_newest().title)
            case "show":
                text = _newest().as_text(
                    method=options["method"], level=options["level"]
                )
                self.stdout.write(text)
            case "export":
                write_xlsx(_newest(), options["file"])
                self.stdout.write(f"Written: {options['file']}")
            case "lead-time":
                try:
                    set_lead_time(options["key"], options["text"], by=options["by"])
                except ValueError as error:
                    raise CommandError(str(error)) from error


def _newest() -> Catalogue:
    catalogue = latest()
    if catalogue is None:
        raise CommandError("no catalogue yet: run `compliance_catalogue load` first")
    return catalogue
