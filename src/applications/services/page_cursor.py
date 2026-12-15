"""
Module name   : applications.services.page_cursor
Purpose       : Encode and decode the opaque keyset cursor of the applications list.
Description   : base64url (no padding) of "v1|<submittedAt ISO 8601 UTC, ms>|<row id>".
                Decoding checks length, alphabet, version, date and id and refuses anything
                else with VALIDATION_ERROR on `cursor` (S3-SEC-07). The cursor is not a secret
                and grants nothing: the procedure still filters by the session user
                (S3-SEC-11). Cursor-based paging: S3-API-16.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SVC-01      Requirements : REQ-TBD
Unit tests    : src/applications/tests/test_applications_units.py (UT-160..UT-162)
Hard-coding approval : HC-001 (longest cursor 200 characters)
Security notes: S3-API-16, S3-SEC-07
Sample execute: decode_cursor(encode_cursor(KeysetPosition(datetime.now(UTC), 42)))

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
2026-12-12 | Project-Kits R06 | CR-0001 | Python 3.14 | Ruff py314 format: except clause without brackets (PEP 758)
"""

from __future__ import annotations

import base64
import binascii
import re
from datetime import UTC, datetime

from applications.domain import KeysetPosition
from common.errors import ProblemDetail, ProblemError

MAX_CURSOR_LENGTH = 200  # D-14: HC-001
_ALPHABET = re.compile(r"^[A-Za-z0-9_-]+$")
_PAYLOAD = re.compile(
    r"^v1\|(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z)\|([1-9]\d{0,17})$"
)


def _iso(moment: datetime) -> str:
    return (
        moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    )


def encode_cursor(position: KeysetPosition) -> str:
    raw = f"v1|{_iso(position.submitted_at)}|{position.row_id}".encode()
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _invalid() -> ProblemError:
    return ProblemError("VALIDATION_ERROR", [ProblemDetail("cursor", "invalid_cursor")])


def decode_cursor(cursor: str) -> KeysetPosition:
    if not 0 < len(cursor) <= MAX_CURSOR_LENGTH or not _ALPHABET.fullmatch(cursor):
        raise _invalid()
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        text = base64.urlsafe_b64decode(padded).decode("utf-8")
    except binascii.Error, UnicodeDecodeError, ValueError:
        raise _invalid() from None
    match = _PAYLOAD.fullmatch(text)
    if match is None:
        raise _invalid()
    try:
        moment = datetime.strptime(match.group(1), "%Y-%m-%dT%H:%M:%S.%fZ").replace(
            tzinfo=UTC
        )
    except ValueError:
        raise _invalid() from None
    return KeysetPosition(moment, int(match.group(2)))
