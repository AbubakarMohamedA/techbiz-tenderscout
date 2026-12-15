"""
Module name   : common.context
Purpose       : Per-request correlation values (request ID, trace ID, user, client) in contextvars.
Description   : The request-context middleware sets these at the start of each request and
                resets them at the end; the JSON log formatter, the Problem Details renderer
                and the repositories read them, so every log line, error and procedure call
                carries the same request ID (3D §5.3.4 "Correlation"; S3-API-15, S3-OPS-08).
                contextvars work for both WSGI threads and ASGI tasks.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 LOG-02      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_units.py (UT-020, UT-021); tests/api/test_http_rules.py (IT-060..IT-071)
Hard-coding approval : none
Security notes: S3-API-15, S3-OPS-08
Sample execute: current_request_id()

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import uuid
from contextvars import ContextVar
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class RequestContext:
    request_id: str
    trace_id: str | None = None
    user_id: str | None = None  # IdP subject (pseudonymous)
    client_id: str | None = None  # OAuth client of the caller


_current: ContextVar[RequestContext | None] = ContextVar(
    "request_context", default=None
)


def set_context(context: RequestContext | None) -> object:
    """Set the context; returns a token for reset_context()."""
    return _current.set(context)


def reset_context(token: object) -> None:
    _current.reset(token)  # type: ignore[arg-type]


def current_context() -> RequestContext | None:
    return _current.get()


def current_request_id() -> str:
    """The request ID, or a fresh UUID outside a request (management commands)."""
    context = _current.get()
    return context.request_id if context else str(uuid.uuid4())


def bind_principal(user_id: str, client_id: str | None) -> None:
    """Record the authenticated caller for the log lines that follow."""
    context = _current.get()
    if context is not None:
        _current.set(replace(context, user_id=user_id, client_id=client_id))
