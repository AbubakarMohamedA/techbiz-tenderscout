"""The database backup by hand (§16, ADR 0053). Beat runs `ops.backup` every night.

manage.py backup run                 dump now, prove it restores, drop dumps past retention
manage.py backup restore-check FILE  restore FILE into a throwaway database and count its rows
manage.py backup list                the dumps in the backup folder, oldest first
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connection
from django.utils import timezone

from tenderscout.ops import backup as ops


class Command(BaseCommand):
    help = "Back up the database now, check that a dump restores, or list the dumps."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("action", choices=("run", "restore-check", "list"))
        parser.add_argument("file", nargs="?", type=Path)

    def handle(self, *_args: Any, action: str, file: Path | None, **_: Any) -> None:
        db = ops.database_of(connection.settings_dict)
        try:
            if action == "run":
                done = ops.nightly(db, timezone.now())
                self.stdout.write(
                    f"Backup written: {done.dump} ({done.dump.stat().st_size} bytes); restore OK,"
                    f" {len(done.report.tables)} tables; {len(done.removed)} old dumps removed."
                )
            elif action == "restore-check":
                if file is None:
                    raise CommandError("restore-check needs the dump file")
                report = ops.restore_check(file, db)
                rows = sum(report.tables.values())
                self.stdout.write(f"{len(report.tables)} tables restored, {rows} rows.")
            else:
                for path in sorted(ops.backup_folder().glob("tenderscout-*.dump")):
                    self.stdout.write(f"{path.name}  {path.stat().st_size} bytes")
        except ops.BackupError as error:
            raise CommandError(str(error)) from error
