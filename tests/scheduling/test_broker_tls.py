"""Celery checks the certificate of a Redis reached over TLS. Its transport does not do so by
itself: a `rediss://` address alone means CERT_NONE (ADR 0011)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.fr("FR-007")

SRC = Path(__file__).resolve().parents[2] / "src"
SHOW = """
import django; django.setup()
from config.celery import app
ssl = app.connection_for_write().ssl or {}
print(repr(ssl.get("ssl_cert_reqs")), ssl.get("ssl_check_hostname"), bool(ssl))
"""


def _broker_ssl(redis_url: str) -> str:
    return subprocess.run(  # noqa: S603 - fixed interpreter and arguments
        [sys.executable, "-c", SHOW],
        cwd=SRC,
        env={
            "PATH": os.environ.get("PATH", ""),
            "DJANGO_SETTINGS_MODULE": "config.settings.dev",
            "REDIS_URL": redis_url,
        },
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    ).stdout.strip()


def test_the_broker_certificate_and_host_name_are_checked() -> None:
    shown = _broker_ssl("rediss://:not-real@redis.example.invalid:6379/0")
    assert shown == "<VerifyMode.CERT_REQUIRED: 2> True True"


def test_a_local_broker_without_tls_still_works() -> None:
    assert _broker_ssl("redis://127.0.0.1:6390/0") == "None None False"
