"""Daily PostgreSQL backup with a tested restore (blueprint §16 Backups, go-live check A12, ADR 0053).

    dump(db, folder, now)        pg_dump in custom format to <folder>/tenderscout-<UTC time>.dump
    restore_check(dump, db)      pg_restore into a new throwaway database, count rows, drop it
    prune(folder, keep_days)     remove our dumps older than the retention (30 days)

`pg_dump` and `pg_restore` come from PATH (postgresql-client in the web image). The password goes to
them in PGPASSWORD, never on the command line; errors name the program and its exit code only.
"""

from __future__ import annotations

import datetime as dt
import re
import secrets
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import psycopg
from django.conf import settings
from psycopg import sql

THROWAWAY_PREFIX = "tenderscout_restore_"
_NAME = re.compile(r"^tenderscout-(\d{8}T\d{6}Z)\.dump$")
_STAMP = "%Y%m%dT%H%M%SZ"
_TIMEOUT_S = 6 * 60 * 60
# The programs are started by full path; this is only for what they start themselves.
_PATH = "/usr/local/bin:/usr/bin:/bin"


class BackupError(Exception):
    """The message never holds a password or a connection string."""


@dataclass(frozen=True)
class Database:
    name: str
    user: str
    password: str = field(repr=False)
    host: str
    port: int
    options: dict[str, Any] = field(default_factory=dict)

    def environment(self) -> dict[str, str]:
        """What the PostgreSQL programs need besides their arguments."""
        env = {
            "PATH": _PATH,
            "PGPASSWORD": self.password,
        }
        for key, name in (
            ("sslmode", "PGSSLMODE"),
            ("sslrootcert", "PGSSLROOTCERT"),
            ("connect_timeout", "PGCONNECT_TIMEOUT"),
        ):
            if key in self.options:
                env[name] = str(self.options[key])
        return env

    def arguments(self, name: str) -> list[str]:
        return ["--host", self.host, "--port", str(self.port), "--username", self.user,
                "--dbname", name, "--no-password"]  # fmt: skip

    def connect_args(self, name: str) -> dict[str, Any]:
        return {
            "dbname": name,
            "user": self.user,
            "password": self.password,
            "host": self.host,
            "port": self.port,
        } | self.options


def database_of(settings_dict: dict[str, Any]) -> Database:
    """From a Django DATABASES entry."""
    return Database(
        name=settings_dict["NAME"],
        user=settings_dict["USER"],
        password=settings_dict["PASSWORD"],
        host=settings_dict["HOST"],
        port=int(settings_dict["PORT"]),
        options=dict(settings_dict.get("OPTIONS") or {}),
    )


@dataclass(frozen=True)
class RestoreReport:
    database: str
    tables: dict[str, int]


def backup_folder() -> Path:
    return Path(settings.TENDERSCOUT_CONFIG.settings.backup.folder)


def _program(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise BackupError(f"{name} is not installed")
    return path


def _run(args: list[str], *, env: dict[str, str]) -> None:
    """Runs a PostgreSQL program; its output stays out of our errors (it may name the server)."""
    name = Path(args[0]).name
    try:
        subprocess.run(  # noqa: S603 - fixed programs, arguments from our settings
            args, env=env, capture_output=True, timeout=_TIMEOUT_S, check=True
        )
    except subprocess.CalledProcessError as error:
        raise BackupError(f"{name} failed (exit {error.returncode})") from None
    except subprocess.TimeoutExpired:
        raise BackupError(f"{name} took longer than {_TIMEOUT_S} s") from None


def dump(db: Database, folder: Path, now: dt.datetime) -> Path:
    """The whole database, compressed, in a file only our user can read."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"tenderscout-{now.astimezone(dt.UTC).strftime(_STAMP)}.dump"
    part = target.with_suffix(".part")
    part.touch(mode=0o600)
    part.chmod(0o600)
    try:
        _run(
            [_program("pg_dump"), *db.arguments(db.name), "--format", "custom",
             "--file", str(part)],
            env=db.environment(),
        )  # fmt: skip
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)
    return target


def _tables(conn: psycopg.Connection[Any]) -> dict[str, int]:
    names = conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = %s ORDER BY tablename",
        ["public"],
    ).fetchall()
    counts: dict[str, int] = {}
    for (name,) in names:
        query = sql.SQL("SELECT count(*) FROM {}").format(
            sql.Identifier("public", name)
        )
        row = conn.execute(query).fetchone()
        counts[name] = int(row[0]) if row else 0
    return counts


def restore_check(dump_path: Path, db: Database) -> RestoreReport:
    """Restores the dump into a new database on the same server and counts every table's rows. The
    throwaway database is dropped afterwards, also when the restore fails."""
    restore = _program("pg_restore")
    scratch = THROWAWAY_PREFIX + secrets.token_hex(6)
    with psycopg.connect(**db.connect_args(db.name), autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(scratch)))
        try:
            try:
                _run(
                    [restore, *db.arguments(scratch), "--exit-on-error", "--no-owner",
                     "--no-acl", str(dump_path)],
                    env=db.environment(),
                )  # fmt: skip
            except BackupError as error:
                raise BackupError(f"restore failed: {error}") from None
            with psycopg.connect(**db.connect_args(scratch)) as conn:
                tables = _tables(conn)
            if not tables.get("django_migrations"):
                raise BackupError(
                    "restore failed: no migrations in the restored database"
                )
        finally:
            admin.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(
                    sql.Identifier(scratch)
                )
            )
    return RestoreReport(database=scratch, tables=tables)


def _dumps(folder: Path) -> list[tuple[dt.datetime, Path]]:
    if not folder.is_dir():
        return []
    found = []
    for path in folder.iterdir():
        match = _NAME.match(path.name)
        if match:
            when = dt.datetime.strptime(match.group(1), _STAMP).replace(tzinfo=dt.UTC)
            found.append((when, path))
    return sorted(found)


def latest(folder: Path) -> Path | None:
    dumps = _dumps(folder)
    return dumps[-1][1] if dumps else None


def prune(folder: Path, keep_days: int, now: dt.datetime) -> list[Path]:
    """Removes our dumps older than `keep_days`; other files in the folder are left alone."""
    cutoff = now - dt.timedelta(days=keep_days)
    removed = [path for when, path in _dumps(folder) if when < cutoff]
    for path in removed:
        path.unlink()
    return removed


@dataclass(frozen=True)
class Nightly:
    dump: Path
    report: RestoreReport
    removed: list[Path]


def nightly(db: Database, now: dt.datetime) -> Nightly:
    """Dump, prove the dump restores, then drop the dumps past retention. Nothing is pruned when
    the new dump does not restore."""
    folder = backup_folder()
    written = dump(db, folder, now)
    report = restore_check(written, db)
    keep = settings.TENDERSCOUT_CONFIG.settings.backup.keep_days
    return Nightly(written, report, prune(folder, keep, now))
