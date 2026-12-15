"""
Module name   : common.logging
Purpose       : The one logging wrapper: JSON lines to standard output with an allow-list.
Description   : JsonFormatter writes one JSON object per record with the time (UTC), level,
                logger, event and the request context (requestId, traceId, userId, clientId).
                The event is the record's message *template*: arguments are never merged
                into it, so a value cannot reach the log through a message string (3D §4.5).
                Extra fields go through sanitise_fields(): only keys in ALLOWED_FIELDS are
                written; any other key becomes "[REDACTED]" (InfoSec 11.14.10.1; S3-OPS-04).
                Strings are cut to 200 characters and control characters escaped (S3-OPS-05).
                Exceptions are logged as class names and code locations only, never their
                messages, which may carry data (for example database error text).
                log_event() is the call the application uses (S3-OPS-02, S3-OPS-03).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 LOG-01      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_logging.py (UT-001..UT-009)
Hard-coding approval : HC-001 (longest logged string 200 characters)
Security notes: S3-OPS-02, S3-OPS-03, S3-OPS-04, S3-OPS-05
Sample execute: log_event(logger, "security.access_denied", code="ACCESS_DENIED")

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import json
import logging
import re
import traceback
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from common.context import current_context

REDACTED = "[REDACTED]"
MAX_STRING = 200  # D-14: HC-001
MAX_ITEMS = 20
_CONTROL = re.compile("[\u0000-\u001f\u007f-\u009f  ]")

#: Field names that may be logged as they are. IDs are pseudonymous (IdP subject,
#: OAuth client ID); the client address is logged masked (S3-OPS-02 "client IP or key").
ALLOWED_FIELDS = frozenset(
    {
        "requestId",
        "traceId",
        "event",
        "method",
        "endpoint",
        "status",
        "durationMs",
        "requestBytes",
        "responseBytes",
        "clientAddress",
        "clientId",
        "userId",
        "code",
        "reason",
        "fields",
        "route",
        "scope",
        "errorName",
        "stack",
        "sqlState",
        "env",
        "driver",
        "version",
        "problems",
    }
)

#: Names that are always secret or personal: a second line of defence and the test list.
DENIED_FIELDS = (
    "password",
    "authorization",
    "cookie",
    "token",
    "access_token",
    "secret",
    "id_number",
    "national_id",
    "kra_pin",
    "phone",
    "msisdn",
    "email",
    "name",
    "date_of_birth",
)


def sanitise_string(value: str) -> str:
    cut = value[:MAX_STRING] + "…" if len(value) > MAX_STRING else value
    return _CONTROL.sub(lambda m: f"\\u{ord(m.group(0)):04x}", cut)


def _sanitise_value(value: object) -> object:
    if isinstance(value, str):
        return sanitise_string(value)
    if isinstance(value, bool | int | float) or value is None:
        return value
    if isinstance(value, list | tuple):
        return [
            _sanitise_value(v)
            if isinstance(v, str | int | float | bool)
            else "[OBJECT]"
            for v in value[:MAX_ITEMS]
        ]
    return "[OBJECT]"


def sanitise_fields(fields: Mapping[str, object]) -> dict[str, object]:
    """Allow-listed keys keep their (sanitised) value; every other key is redacted."""
    return {
        key: _sanitise_value(value) if key in ALLOWED_FIELDS else REDACTED
        for key, value in fields.items()
        if value is not None
    }


def mask_address(address: str | None) -> str | None:
    """IPv4 -> last octet zeroed; IPv6 -> first three groups kept (pseudonymised)."""
    if not address:
        return None
    v4 = re.fullmatch(r"(?:::ffff:)?(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.\d{1,3}", address)
    if v4:
        return f"{v4.group(1)}.{v4.group(2)}.{v4.group(3)}.0"
    return ":".join(address.split(":")[:3]) + "::"


def exception_frames(exc: BaseException) -> list[str]:
    """Code locations of a traceback ('file:line function'), without any message text."""
    frames = traceback.extract_tb(exc.__traceback__)[-8:]
    return [f"{f.filename.rsplit('/', 2)[-1]}:{f.lineno} {f.name}" for f in frames]


class JsonFormatter(logging.Formatter):
    """One JSON object per line; see the module docstring for the rules."""

    def format(self, record: logging.LogRecord) -> str:
        context = current_context()
        line: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname,
            "logger": record.name,
            "event": sanitise_string(str(record.msg)),
        }
        if context is not None:
            line.update(
                sanitise_fields(
                    {
                        "requestId": context.request_id,
                        "traceId": context.trace_id,
                        "userId": context.user_id,
                        "clientId": context.client_id,
                    }
                )
            )
        status = getattr(record, "status_code", None)  # django.request sets it
        if isinstance(status, int):
            line["status"] = status
        fields = getattr(record, "fields", None)
        if isinstance(fields, Mapping):
            line.update(sanitise_fields(fields))
        if record.exc_info and record.exc_info[1] is not None:
            exc = record.exc_info[1]
            line["errorName"] = type(exc).__name__
            line["stack"] = exception_frames(exc)
        return json.dumps(line, ensure_ascii=False, separators=(",", ":"))


def log_event(
    logger: logging.Logger,
    event: str,
    *,
    level: int = logging.INFO,
    exc: BaseException | None = None,
    **fields: object,
) -> None:
    """Log a fixed-vocabulary event with allow-listed fields (S3-OPS-03)."""
    exc_info = (type(exc), exc, exc.__traceback__) if exc is not None else None
    logger.log(level, event, extra={"fields": fields}, exc_info=exc_info)
