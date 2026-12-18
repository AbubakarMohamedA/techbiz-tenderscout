"""Typed reading of environment variables that collects every problem instead of failing early.

Each problem names the variable and the rule, never the value, so a secret cannot reach an
error message or a log. Secrets may be given as the variable itself or as <NAME>_FILE, the
path of a mounted file (not both).
"""

from __future__ import annotations

import re
import zoneinfo
from collections.abc import Mapping
from datetime import date, time
from pathlib import Path

from common.cron import is_valid_cron
from common.secret_files import SecretReader, SecretUnreadable, read_secret_file

_LINE = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$")
_INTEGER = re.compile(r"^-?[0-9]{1,15}$")
_NUMBER = re.compile(r"^-?[0-9]{1,9}(\.[0-9]{1,6})?$")
_CLOCK = re.compile(r"^([01][0-9]|2[0-3]):([0-5][0-9])$")
_EMAIL = re.compile(r"^[^@\s,]+@[^@\s,]+\.[^@\s,]+$")


class ConfigError(Exception):
    """Settings are missing or invalid. Carries variable and file names only, never values."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("Invalid settings: " + "; ".join(problems))
        self.problems = problems


def read_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=value lines; '#' comments and blank lines are skipped. No expansion."""
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _LINE.match(line)
        if match is None:
            raise ConfigError([f"{path.name}: unreadable line"])
        values[match.group(1)] = match.group(2).strip().strip('"')
    return values


class EnvReader:
    def __init__(
        self,
        environ: Mapping[str, str],
        read_secret: SecretReader = read_secret_file,
    ) -> None:
        self._environ = environ
        self._read_secret = read_secret
        self.problems: list[str] = []

    def problem(self, message: str) -> None:
        self.problems.append(message)

    def text(self, key: str, default: str = "") -> str:
        return self._environ.get(key, "").strip() or default

    def required(self, key: str) -> str:
        value = self.text(key)
        if not value:
            self.problem(f"{key} is required")
        return value

    def integer(self, key: str, default: int, low: int, high: int) -> int:
        raw = self.text(key, str(default))
        if not _INTEGER.fullmatch(raw) or not low <= int(raw) <= high:
            self.problem(f"{key} must be an integer {low}..{high}")
            return default
        return int(raw)

    def optional_integer(self, key: str, low: int, high: int) -> int | None:
        if not self.text(key):
            return None
        return self.integer(key, 0, low, high)

    def number(self, key: str, default: float, low: float, high: float) -> float:
        raw = self.text(key, str(default))
        if not _NUMBER.fullmatch(raw) or not low <= float(raw) <= high:
            self.problem(f"{key} must be a number {low:g}..{high:g}")
            return default
        return float(raw)

    def boolean(self, key: str, default: bool) -> bool:
        raw = self.text(key, "true" if default else "false").lower()
        if raw not in ("true", "false"):
            self.problem(f"{key} must be true or false")
            return default
        return raw == "true"

    def choice(self, key: str, options: tuple[str, ...], default: str | None) -> str:
        value = self.required(key) if default is None else self.text(key, default)
        if value and value not in options:
            self.problem(f"{key} must be one of {', '.join(options)}")
        return value

    def subset(
        self, key: str, options: tuple[str, ...], default: str
    ) -> tuple[str, ...]:
        items = tuple(
            i.strip() for i in self.text(key, default).split(",") if i.strip()
        )
        if not set(items) <= set(options):
            self.problem(f"{key} may only list {', '.join(options)}")
        return items

    def secret(self, key: str) -> str:
        """The secret from <key> or from the file named by <key>_FILE (never both)."""
        inline = self.text(key)
        path = self.text(f"{key}_FILE")
        if inline and path:
            self.problem(f"{key} and {key}_FILE are both set: use one")
            return ""
        if not path:
            return inline
        try:
            value = self._read_secret(path).strip()
        except SecretUnreadable as error:
            self.problem(f"{key}_FILE {error}")
            return ""
        if not value:
            self.problem(f"{key}_FILE is empty")
        return value

    def required_secret(self, key: str) -> str:
        value = self.secret(key)
        if not value and not any(p.startswith(f"{key}_FILE") for p in self.problems):
            self.problem(f"{key} or {key}_FILE is required")
        return value

    def iso_date(self, key: str, default: date) -> date:
        raw = self.text(key, default.isoformat())
        try:
            return date.fromisoformat(raw)
        except ValueError:
            self.problem(f"{key} must be a date YYYY-MM-DD")
            return default

    def clock(self, key: str, default: time) -> time:
        match = _CLOCK.fullmatch(self.text(key, default.strftime("%H:%M")))
        if match is None:
            self.problem(f"{key} must be a time HH:MM (24-hour)")
            return default
        return time(int(match.group(1)), int(match.group(2)))

    def cron(self, key: str, default: str) -> str:
        value = self.text(key, default)
        if not is_valid_cron(value):
            self.problem(
                f"{key} is not a valid cron expression "
                "(five numeric fields: minute hour day month weekday)"
            )
        return value

    def timezone(self, key: str, default: str) -> str:
        value = self.text(key, default)
        if value not in zoneinfo.available_timezones():
            self.problem(f"{key} is not a known time zone")
        return value

    def emails(self, key: str) -> tuple[str, ...]:
        items = tuple(i.strip() for i in self.text(key).split(",") if i.strip())
        if not all(_EMAIL.fullmatch(i) for i in items):
            self.problem(f"{key} must list e-mail addresses separated by commas")
        return items
