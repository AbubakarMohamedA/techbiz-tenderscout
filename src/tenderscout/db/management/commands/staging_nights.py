"""Go-live check A1: were both portals read on every scheduled run of the last nights? (§19.2)

manage.py staging_nights                     the last five nights up to yesterday
manage.py staging_nights --until 2026-12-30 --nights 5

Exits 1 while fewer nights in a row are good. A1 is waived (blueprint 3.11); this measures anyway.
"""

from __future__ import annotations

import datetime as dt
import sys
from typing import Any

from django.core.management.base import BaseCommand, CommandParser
from django.utils import timezone

from tenderscout.ops import nights


class Command(BaseCommand):
    help = "Count the consecutive staging nights on which every scheduled portal run succeeded."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--until", type=dt.date.fromisoformat, default=None)
        parser.add_argument("--nights", dest="count", type=int, default=5)

    def handle(self, *_args: Any, until: dt.date | None, count: int, **_: Any) -> None:
        last = until or timezone.localdate() - dt.timedelta(days=1)
        code = nights.main(last, nights.scheduled_crons(), count, self.stdout)
        if code:
            sys.exit(code)
