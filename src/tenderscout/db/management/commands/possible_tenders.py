"""`manage.py possible_tenders`: the possible software tenders, and /promote from the command line
(FR-017, README §3)."""

from __future__ import annotations

from argparse import ArgumentParser
from typing import Any

from django.core.management import BaseCommand

from tenderscout.classify import possible_section, promote


class Command(BaseCommand):
    help = "Tenders that the classifier is unsure about: list them, or promote one."

    def add_arguments(self, parser: ArgumentParser) -> None:
        actions = parser.add_subparsers(dest="action", required=True)
        actions.add_parser("show", help="print the list, with links")
        one = actions.add_parser("promote", help="run the full pipeline on one tender")
        one.add_argument("id")

    def handle(self, *args: Any, **options: Any) -> None:
        if options["action"] == "show":
            self.stdout.write(possible_section())
        else:
            self.stdout.write(promote(options["id"]))
