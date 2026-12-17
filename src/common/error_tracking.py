"""Errors to Sentry (blueprint §5.3, §17; ADR 0041), only when SENTRY_DSN is set.

Every error that is logged, and every exception that nobody caught, becomes an event. The rules are
those of common.logging: an event is built anew from an allow-list, so messages of exceptions,
variables, requests, task arguments and names of this machine never leave it. Only the integrations
named here are on; Sentry's own one for Claude would send prompts.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import sentry_sdk
from sentry_sdk.integrations.atexit import AtexitIntegration
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.dedupe import DedupeIntegration
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.excepthook import ExcepthookIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.threading import ThreadingIntegration
from sentry_sdk.transport import Transport
from sentry_sdk.utils import BadDsn

from common.config_types import EnvSettings
from common.env_reader import ConfigError
from common.logging import sanitise_fields

_EVENT = (
    "event_id", "timestamp", "platform", "level", "logger", "environment", "release",
    "server_name", "transaction", "sdk",
)  # fmt: skip
_FRAME = ("function", "module", "filename", "lineno", "in_app")


def start(env: EnvSettings, transport: type[Transport] | None = None) -> bool:
    """Call once per process, from the settings. False: there is no DSN, so nothing is sent."""
    dsn = env.services.sentry_dsn
    if not dsn:
        return False
    try:
        sentry_sdk.init(
            dsn=dsn,
            environment=env.app_env,
            server_name=f"tenderscout-{env.app_env}",
            transport=transport,
            default_integrations=False,
            auto_enabling_integrations=False,
            integrations=[
                AtexitIntegration(callback=lambda pending, timeout: None),
                CeleryIntegration(),
                DedupeIntegration(),
                DjangoIntegration(),
                ExcepthookIntegration(),
                LoggingIntegration(
                    level=None, event_level=logging.ERROR, breadcrumb_level=None
                ),
                ThreadingIntegration(),
            ],
            data_collection={
                "user_info": False,
                "cookies": {"mode": "off"},
                "http_headers": {"request": {"mode": "off"}},
                "http_bodies": [],
                "url_query_params": {"mode": "off"},
                "database_query_data": False,
                "queues": False,
                "stack_frame_variables": False,
                "frame_context_lines": 0,
            },
            max_request_body_size="never",
            max_breadcrumbs=0,
            auto_session_tracking=False,
            send_client_reports=False,
            before_send=_only_allowed,
        )
    except BadDsn:
        raise ConfigError(["SENTRY_DSN is not a Sentry DSN"]) from None
    return True


def _only_allowed(event: Any, _hint: Any) -> Any:
    kept = {key: event[key] for key in _EVENT if key in event}
    if entry := event.get("logentry"):
        kept["logentry"] = {"message": entry.get("message")}  # the template, as logged
    fields = (event.get("extra") or {}).get("fields")
    if isinstance(fields, Mapping):
        kept["extra"] = sanitise_fields(fields)
    if errors := event.get("exception"):
        kept["exception"] = {"values": [_error(one) for one in errors["values"]]}
    return kept


def _error(error: Mapping[str, Any]) -> dict[str, Any]:
    """The class and the places in the code, without the message."""
    frames = (error.get("stacktrace") or {}).get("frames") or []
    return {
        "type": error.get("type"),
        "module": error.get("module"),
        "mechanism": error.get("mechanism"),
        "stacktrace": {"frames": [{k: f[k] for k in _FRAME if k in f} for f in frames]},
    }
