"""Checking what a portal's internal API answers (§4): its shape can change without notice.

Errors are told by place and kind, never with values: what is stored and sent holds no text of
the page.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, BeforeValidator, ConfigDict, ValidationError

NAIROBI = ZoneInfo("Africa/Nairobi")


class Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


def nairobi(value: str, form: str) -> datetime:
    """The portals give local time in Nairobi, with no zone."""
    return datetime.strptime(value, form).replace(tzinfo=NAIROBI)


def local_time(form: str) -> BeforeValidator:
    """For a datetime field written in `form`."""

    def read(value: object) -> object:
        if not isinstance(value, str):
            return value  # left to the type check: a number is an error
        try:
            return nairobi(value, form)
        except ValueError:
            raise ValueError("not a portal local time") from None

    return BeforeValidator(read)


def place(exc: ValidationError, prefix: str = "") -> str:
    """The first error's place and kind, e.g. "data[1].close_at: missing"."""
    error = exc.errors(include_input=False, include_url=False)[0]
    steps = "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in error["loc"])
    return f"{(prefix + steps).lstrip('.') or 'body'}: {error['type']}"
