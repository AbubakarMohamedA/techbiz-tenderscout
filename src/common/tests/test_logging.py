"""
Module name   : common.tests.test_logging
Purpose       : Unit tests for the logging wrapper (UT-001..UT-009).
Description   : Proves that personal data and secrets never reach the sink: unknown keys are
                redacted, message arguments are dropped, control characters are escaped,
                long strings cut, exceptions logged without their message, addresses masked
                (3D §4.5, §4.11 "Logging"; S3-OPS-04, S3-OPS-05).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 LOG-01      Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest src/common/tests/test_logging.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import json
import logging

import pytest

from common.context import RequestContext, bind_principal, reset_context, set_context
from common.logging import (
    DENIED_FIELDS,
    REDACTED,
    JsonFormatter,
    log_event,
    mask_address,
    sanitise_fields,
    sanitise_string,
)


def _format(record: logging.LogRecord) -> dict[str, object]:
    return json.loads(JsonFormatter().format(record))  # type: ignore[no-any-return]


def _record(
    msg: str, *args: object, fields: dict[str, object] | None = None
) -> logging.LogRecord:
    record = logging.LogRecord("t", logging.INFO, __file__, 1, msg, args, None)
    if fields is not None:
        record.fields = fields
    return record


@pytest.mark.parametrize("key", DENIED_FIELDS)
def test_ut001_personal_and_secret_keys_are_redacted(key: str) -> None:
    assert sanitise_fields({key: "0712345678"})[key] == REDACTED


def test_ut002_message_arguments_never_reach_the_log() -> None:
    line = _format(_record("user %s signed in", "jane.doe@example.com"))
    assert line["event"] == "user %s signed in"
    assert "jane.doe" not in json.dumps(line)


def test_ut003_control_characters_are_escaped() -> None:
    assert sanitise_string("a\r\nb ") == "a\\u000d\\u000ab\\u2028"


def test_ut004_long_strings_are_cut() -> None:
    assert len(sanitise_string("x" * 500)) == 201


def test_ut005_values_are_sanitised_by_type() -> None:
    out = sanitise_fields(
        {"status": 200, "fields": ["a", {"x": 1}], "code": None, "reason": object()}
    )
    assert out == {"status": 200, "fields": ["a", "[OBJECT]"], "reason": "[OBJECT]"}


def test_ut006_exceptions_are_logged_without_their_message() -> None:
    try:
        raise ValueError("national id 12345678")
    except ValueError as exc:
        record = _record("server.error")
        record.exc_info = (ValueError, exc, exc.__traceback__)
    line = _format(record)
    assert line["errorName"] == "ValueError"
    assert "12345678" not in json.dumps(line)
    assert isinstance(line["stack"], list)


def test_ut007_request_context_is_added() -> None:
    token = set_context(RequestContext("rid-1", trace_id="t" * 32))
    try:
        bind_principal("citizen-demo-001", "portal")
        line = _format(_record("x", fields={"name": "Jane"}))
    finally:
        reset_context(token)
    assert line["requestId"] == "rid-1"
    assert line["userId"] == "citizen-demo-001"
    assert line["clientId"] == "portal"
    assert line["name"] == REDACTED


def test_ut008_addresses_are_masked() -> None:
    assert mask_address("192.168.10.77") == "192.168.10.0"
    assert mask_address("::ffff:10.1.2.3") == "10.1.2.0"
    assert mask_address("2001:db8:85a3:0:0:8a2e:370:7334") == "2001:db8:85a3::"
    assert mask_address("") is None


def test_ut009_log_event_passes_fields(caplog: pytest.LogCaptureFixture) -> None:
    logger = logging.getLogger("citizen_api.test")
    with caplog.at_level(logging.INFO, logger="citizen_api.test"):
        log_event(
            logger,
            "security.access_denied",
            code="ACCESS_DENIED",
            exc=RuntimeError("x"),
        )
    record = caplog.records[-1]
    assert record.msg == "security.access_denied"
    assert record.fields == {"code": "ACCESS_DENIED"}  # type: ignore[attr-defined]
    assert record.exc_info is not None
