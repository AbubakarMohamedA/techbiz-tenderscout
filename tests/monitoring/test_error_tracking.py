"""Sentry (§5.3): off without a DSN, and nothing of a tender, a person or a secret leaves with an
error. Nothing is sent here: a stand-in keeps what would go."""

from __future__ import annotations

import dataclasses
import json
import logging
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import sentry_sdk
from celery import shared_task
from django.conf import settings as django_settings
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport

from common import error_tracking
from common.env_reader import ConfigError
from common.logging import log_event

pytestmark = pytest.mark.fr("FR-047")

ROOT = Path(__file__).resolve().parents[2]
DSN = "https://public@sentry.example.invalid/1"
SECRET = "the-words-of-a-tender-0712345678"  # noqa: S105

logger = logging.getLogger("tenderscout.monitoring.test")


class Kept(Transport):
    """Stands in for the network."""

    envelopes: list[Envelope]

    def __init__(self, options: Any = None) -> None:
        super().__init__(options)
        Kept.envelopes = []

    def capture_envelope(self, envelope: Envelope) -> None:
        Kept.envelopes.append(envelope)


def events() -> list[dict[str, Any]]:
    found = [envelope.get_event() for envelope in Kept.envelopes]
    return [json.loads(json.dumps(event, default=str)) for event in found if event]


def env(dsn: str) -> Any:
    now = django_settings.TENDERSCOUT_ENV
    services = dataclasses.replace(now.services, sentry_dsn=dsn)
    return dataclasses.replace(now, services=services, app_env="staging")


@pytest.fixture
def sentry() -> Iterator[None]:
    error_tracking.start(env(DSN), transport=Kept)
    yield
    sentry_sdk.get_client().close(timeout=0)
    sentry_sdk.get_global_scope().set_client(None)


def fail_with(text: str) -> None:
    local_variable = text
    raise ValueError(f"could not read {local_variable}")


def test_without_a_dsn_sentry_is_off() -> None:
    assert error_tracking.start(env(""), transport=Kept) is False
    assert not sentry_sdk.get_client().is_active()


@pytest.mark.parametrize(("dsn", "active"), [(DSN, "True"), ("", "False")])
def test_a_process_starts_with_and_without_a_dsn(dsn: str, active: str) -> None:
    """In a fresh interpreter, as the workers do. Nothing is sent: nothing breaks in it."""
    script = (
        "import django; django.setup(); import sentry_sdk;"
        " print(sentry_sdk.get_client().is_active())"
    )
    result = subprocess.run(  # noqa: S603 - fixed interpreter and arguments
        [sys.executable, "-c", script],
        cwd=ROOT / "src",
        env={
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(ROOT / "build"),
            "DJANGO_SETTINGS_MODULE": "config.settings.dev",
            "SENTRY_DSN": dsn,
        },
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == active


def test_the_tests_and_a_fresh_machine_have_it_off() -> None:
    assert django_settings.TENDERSCOUT_ENV.services.sentry_dsn == ""
    assert not sentry_sdk.get_client().is_active()


def test_a_wrong_dsn_stops_the_start_without_showing_it() -> None:
    with pytest.raises(ConfigError) as caught:
        error_tracking.start(env("https://secret-part"), transport=Kept)
    assert "SENTRY_DSN" in str(caught.value)
    assert "secret-part" not in str(caught.value)


@pytest.mark.usefixtures("sentry")
def test_a_logged_error_arrives_without_its_words() -> None:
    try:
        fail_with(SECRET)
    except ValueError as error:
        log_event(
            logger,
            "run.failed",
            level=logging.ERROR,
            exc=error,
            portal="PPIP",
            title=SECRET,
        )
    [event] = events()
    assert SECRET not in json.dumps(event)
    assert event["logentry"] == {"message": "run.failed"}
    assert event["environment"] == "staging"
    assert event["extra"] == {"portal": "PPIP", "title": "[REDACTED]"}
    [error_sent] = event["exception"]["values"]
    assert error_sent["type"] == "ValueError"
    assert "value" not in error_sent
    last = error_sent["stacktrace"]["frames"][-1]
    assert last["function"] == "fail_with"
    assert last["lineno"] > 0
    assert set(last) <= {"function", "module", "filename", "lineno", "in_app"}


@pytest.mark.usefixtures("sentry")
def test_this_machine_and_its_user_are_not_named() -> None:
    logger.error("plain %s", SECRET)
    [event] = events()
    assert event["server_name"] == "tenderscout-staging"
    text = json.dumps(event)
    assert SECRET not in text
    for key in ("user", "request", "breadcrumbs", "modules", "contexts"):
        assert key not in event
    assert "/home/" not in text


@pytest.mark.usefixtures("sentry")
def test_warnings_are_not_errors() -> None:
    logger.warning("llm.paused")
    assert events() == []


@pytest.mark.usefixtures("sentry")
def test_a_task_that_breaks_is_reported_without_its_arguments() -> None:
    @shared_task(name="tests.monitoring.breaks")
    def breaks(text: str) -> None:
        fail_with(text)

    breaks.apply(args=(SECRET,))
    sent = events()
    assert sent
    assert SECRET not in json.dumps(sent)
    assert sent[0]["transaction"] == "tests.monitoring.breaks"


@pytest.mark.usefixtures("sentry")
def test_no_calls_are_traced_and_claude_is_not_watched() -> None:
    client = sentry_sdk.get_client()
    assert not client.options["traces_sample_rate"]
    assert set(client.integrations) == {
        "atexit",
        "celery",
        "dedupe",
        "django",
        "excepthook",
        "logging",
        "threading",
    }
