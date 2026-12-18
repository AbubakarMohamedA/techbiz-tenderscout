"""Daily PostgreSQL backup with a tested restore (blueprint §16 Backups, go-live check A12).

The restore tests use the real test database: `pg_dump` writes it out, `pg_restore` reads it into a
new throwaway database on the same server, the rows are counted and the throwaway database is
dropped again."""

from __future__ import annotations

import datetime as dt
import stat
from pathlib import Path
from typing import Any

import psycopg
import pytest
from django.conf import settings
from django.db import connection
from psycopg import sql

from tenderscout.db.models import CrawlRun, Notification
from tenderscout.monitoring.alerts import BACKUP_FAILED
from tenderscout.ops import backup
from tenderscout.ops.backup import BackupError, Database
from tenderscout.tasks import backup as backup_task

pytestmark = pytest.mark.fr("FR-049")

NOW = dt.datetime(2026, 12, 18, 1, 0, tzinfo=dt.UTC)


def _database() -> Database:
    return backup.database_of(connection.settings_dict)


def _databases_named(prefix: str) -> list[str]:
    db = _database()
    with psycopg.connect(**db.connect_args("postgres"), autocommit=True) as conn:
        rows = conn.execute(
            "SELECT datname FROM pg_database WHERE datname LIKE %s", [prefix + "%"]
        ).fetchall()
    return [row[0] for row in rows]


def _counts(names: list[str]) -> dict[str, int]:
    with connection.cursor() as cursor:
        counts = {}
        for name in names:
            cursor.execute(
                sql.SQL("SELECT count(*) FROM {}")
                .format(sql.Identifier(name))
                .as_string()
            )
            counts[name] = cursor.fetchone()[0]
    return counts


@pytest.mark.django_db(transaction=True)
def test_backup_restore_into_a_clean_database_succeeds(tmp_path: Path) -> None:
    """A12: the dump of a database with rows is restored into a new, empty database, every table
    comes back with the same number of rows, and the throwaway database is gone afterwards."""
    for status in ("SUCCEEDED", "FAILED"):
        CrawlRun.objects.create(portal="PPIP", mode="MAIN", status=status)
    Notification.objects.create(
        channel="email",
        recipient="OWNER",
        template="t",
        payload={"text": "x"},
        status="SENT",
    )
    expected = _counts(["crawl_run", "notification", "django_migrations"])

    dump = backup.dump(_database(), tmp_path, NOW)
    report = backup.restore_check(dump, _database())

    assert report.tables["crawl_run"] == expected["crawl_run"] == 2
    assert report.tables["notification"] == expected["notification"] == 1
    assert report.tables["django_migrations"] == expected["django_migrations"] > 0
    # Every table of the schema is there, including those without rows.
    assert {"tender", "audit_log", "compliance_item"} <= set(report.tables)
    assert report.database.startswith(backup.THROWAWAY_PREFIX)
    assert _databases_named(backup.THROWAWAY_PREFIX) == []


@pytest.mark.django_db(transaction=True)
def test_dump_is_named_by_time_and_closed_to_other_users(tmp_path: Path) -> None:
    dump = backup.dump(_database(), tmp_path, NOW)
    assert dump.name == "tenderscout-20261218T010000Z.dump"
    assert stat.S_IMODE(dump.stat().st_mode) == 0o600
    assert dump.read_bytes()[:5] == b"PGDMP"  # custom format, read by pg_restore
    assert list(tmp_path.glob("*.part")) == []


@pytest.mark.django_db(transaction=True)
def test_a_damaged_dump_fails_the_restore_and_leaves_no_database(
    tmp_path: Path,
) -> None:
    dump = backup.dump(_database(), tmp_path, NOW)
    data = dump.read_bytes()
    dump.write_bytes(data[: len(data) // 2])
    with pytest.raises(BackupError, match="restore failed"):
        backup.restore_check(dump, _database())
    assert _databases_named(backup.THROWAWAY_PREFIX) == []


def test_the_password_is_never_on_the_command_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[list[str], dict[str, str]]] = []

    def fake_run(args: list[str], **kwargs: Any) -> Any:
        seen.append((args, kwargs["env"]))
        Path(args[args.index("--file") + 1]).write_bytes(b"PGDMP")
        return None

    monkeypatch.setattr(backup, "_run", fake_run)
    db = Database(
        name="tenderscout", user="u", password="pw-not-real", host="db", port=5432
    )
    backup.dump(db, tmp_path, NOW)
    args, env = seen[0]
    assert "pw-not-real" not in " ".join(args)
    assert env["PGPASSWORD"] == "pw-not-real"
    assert set(env) <= {
        "PATH",
        "PGPASSWORD",
        "PGSSLMODE",
        "PGSSLROOTCERT",
        "PGCONNECT_TIMEOUT",
    }


def test_a_failing_pg_dump_names_the_program_not_the_password(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = Database(
        name="nope", user="u", password="pw-not-real", host="127.0.0.1", port=9
    )
    with pytest.raises(BackupError) as caught:
        backup.dump(db, tmp_path, NOW)
    assert "pg_dump failed" in str(caught.value)
    assert "pw-not-real" not in str(caught.value)
    assert list(tmp_path.iterdir()) == []


def test_missing_programs_are_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    db = Database(name="x", user="u", password="", host="h", port=5432)
    with pytest.raises(BackupError, match="pg_dump is not installed"):
        backup.dump(db, tmp_path, NOW)


def test_database_settings_with_tls_are_passed_as_environment() -> None:
    db = backup.database_of(
        {
            "NAME": "tenderscout",
            "USER": "app",
            "PASSWORD": "pw-not-real",
            "HOST": "db.example.invalid",
            "PORT": 5432,
            "OPTIONS": {
                "sslmode": "verify-full",
                "sslrootcert": "/ca.pem",
                "connect_timeout": 10,
            },
        }
    )
    env = db.environment()
    assert env["PGSSLMODE"] == "verify-full"
    assert env["PGSSLROOTCERT"] == "/ca.pem"
    assert env["PGCONNECT_TIMEOUT"] == "10"
    assert "pw-not-real" not in repr(db)


def test_backups_older_than_the_retention_are_removed(tmp_path: Path) -> None:
    """§16: retention 30 days. Only our own dump files are touched."""
    for day in (1, 17, 18):
        (tmp_path / f"tenderscout-202612{day:02d}T010000Z.dump").write_bytes(b"x")
    (tmp_path / "tenderscout-20261101T010000Z.dump").write_bytes(b"x")
    (tmp_path / "notes.txt").write_text("keep")
    now = dt.datetime(2027, 1, 16, 1, 0, tzinfo=dt.UTC)

    removed = backup.prune(tmp_path, keep_days=30, now=now)

    assert sorted(p.name for p in removed) == [
        "tenderscout-20261101T010000Z.dump",
        "tenderscout-20261201T010000Z.dump",
    ]
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "notes.txt",
        "tenderscout-20261217T010000Z.dump",
        "tenderscout-20261218T010000Z.dump",
    ]
    assert backup.latest(tmp_path) == tmp_path / "tenderscout-20261218T010000Z.dump"
    assert backup.latest(tmp_path / "missing") is None


@pytest.mark.django_db(transaction=True)
def test_the_nightly_job_dumps_checks_the_restore_and_prunes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backup, "backup_folder", lambda: tmp_path)
    old = tmp_path / "tenderscout-20250101T010000Z.dump"
    old.write_bytes(b"x")
    backup_task.backup()
    dumps = sorted(tmp_path.glob("tenderscout-*.dump"))
    assert len(dumps) == 1 and dumps[0] != old
    assert not Notification.objects.filter(template=BACKUP_FAILED).exists()


@pytest.mark.django_db
def test_a_failed_nightly_backup_alerts_the_owner_and_the_system_admin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backup, "backup_folder", lambda: tmp_path)

    def broken(*_: object, **__: object) -> Path:
        raise BackupError("pg_dump failed (exit 1)")

    monkeypatch.setattr(backup, "dump", broken)
    with pytest.raises(BackupError):
        backup_task.backup()
    rows = Notification.objects.filter(template=BACKUP_FAILED)
    assert sorted(rows.values_list("recipient", flat=True)) == ["OWNER", "SYSTEM_ADMIN"]
    assert "pg_dump failed" in rows[0].payload["text"]
    # A second failure the same day is not told again.
    with pytest.raises(BackupError):
        backup_task.backup()
    assert rows.count() == 2


def test_the_backup_runs_every_night_from_the_settings() -> None:
    entry = settings.CELERY_BEAT_SCHEDULE["backup"]
    assert entry["task"] == "ops.backup"
    cfg = settings.TENDERSCOUT_CONFIG.settings.backup
    assert cfg.keep_days == 30
    assert cfg.folder == "/var/backups/tenderscout"
    minute, hour, *_ = cfg.cron.split()
    assert entry["schedule"].hour == {int(hour)}
    assert entry["schedule"].minute == {int(minute)}


def test_backup_folder_comes_from_the_settings() -> None:
    assert backup.backup_folder() == Path("/var/backups/tenderscout")


@pytest.mark.django_db(transaction=True)
def test_backup_command_runs_and_checks_a_named_dump(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from django.core.management import call_command

    monkeypatch.setattr(backup, "backup_folder", lambda: tmp_path)
    call_command("backup", "run")
    out = capsys.readouterr().out
    assert "Backup written" in out and "restore OK" in out
    dump = backup.latest(tmp_path)
    assert dump is not None
    call_command("backup", "restore-check", str(dump))
    assert "tables restored" in capsys.readouterr().out
    call_command("backup", "list")
    assert dump.name in capsys.readouterr().out


def _missing(name: str) -> str:
    raise BackupError(f"{name} is not installed")


@pytest.mark.django_db
def test_backup_command_errors_are_command_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from django.core.management import CommandError, call_command

    with pytest.raises(CommandError, match="needs the dump file"):
        call_command("backup", "restore-check")
    monkeypatch.setattr(backup, "_program", _missing)
    with pytest.raises(CommandError, match="pg_restore is not installed"):
        call_command("backup", "restore-check", str(tmp_path / "x.dump"))
