"""Per-request correlation values (request ID, trace ID, user) in contextvars.

The request-context middleware sets these at the start of each request and resets them at
the end; the JSON log formatter and the Problem Details renderer read them, so every log line
and error carries the same request ID. contextvars work for WSGI threads and ASGI tasks.
"""

from __future__ import annotations

import uuid
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class RequestContext:
    request_id: str
    trace_id: str | None = None
    user_id: str | None = None  # primary key of the signed-in user (never the username)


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
    """The request ID, or a fresh UUID outside a request (management commands, workers)."""
    context = _current.get()
    return context.request_id if context else str(uuid.uuid4())
