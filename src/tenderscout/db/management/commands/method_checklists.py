"""`manage.py method_checklists`: load, rebuild, show and export the checklists (FR-025), and print
our answers and one tender's differences (FR-027). README §3."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management import BaseCommand, CommandError

from common.app_config_models import METHOD_CODES
from tenderscout.checklists import (
    Checklist,
    checklist,
    compare,
    every_latest,
    latest,
    load_sample,
    rebuild,
)
from tenderscout.checklists.xlsx import write_xlsx
from tenderscout.db.models import Tender


class Command(BaseCommand):
    help = "Method Checklists: the standard checklist of each procurement method."

    def add_arguments(self, parser: ArgumentParser) -> None:
        actions = parser.add_subparsers(dest="action", required=True)
        actions.add_parser("load", help="version 1, from the 21 analysed tenders")
        actions.add_parser("rebuild", help="count again with the learned tenders")
        show = actions.add_parser("show", help="print the newest checklists")
        show.add_argument("method", nargs="?", choices=METHOD_CODES)
        export = actions.add_parser("export", help="write Method_Checklists.xlsx")
        export.add_argument("file", type=Path)
        answers = actions.add_parser(
            "answers", help="print our answers to a checklist (private data)"
        )
        answers.add_argument("method")
        tender = actions.add_parser(
            "tender", help="compare a tender with its checklist (private data)"
        )
        tender.add_argument("tender_id", type=int)

    def handle(self, *args: Any, **options: Any) -> None:
        match options["action"]:
            case "load":
                load_sample()
                self._titles()
            case "rebuild":
                rebuild()
                self._titles()
            case "show":
                shown = _newest(options["method"])
                self.stdout.write("\n\n".join(c.as_text() for c in shown))
            case "export":
                _newest(None)
                write_xlsx(options["file"])
                self.stdout.write(f"Written: {options['file']}")
            case "answers":
                self.stdout.write(
                    checklist(f"/checklist {options['method']}").as_text()
                )
            case "tender":
                self.stdout.write(_compared(options["tender_id"]))

    def _titles(self) -> None:
        self.stdout.write("\n".join(c.title for c in every_latest()))


def _compared(tender_id: int) -> str:
    try:
        return compare(tender_id).as_text()
    except Tender.DoesNotExist:
        raise CommandError(f"no tender {tender_id}") from None


def _newest(method: str | None) -> list[Checklist]:
    if not every_latest():
        raise CommandError("no checklists yet: run `method_checklists load` first")
    if method is None:
        return every_latest()
    checklist = latest(method)
    if checklist is None:
        raise CommandError(f"no checklist for {method}: too few tenders of that method")
    return [checklist]
