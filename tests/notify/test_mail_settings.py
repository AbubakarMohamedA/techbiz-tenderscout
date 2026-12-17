"""The mail server comes from SMTP_* only, with TLS unless it runs on this machine; staging on the
laptop writes to Mailpit, which delivers nothing (ADR 0038)."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
import yaml
from django.conf import settings

from common.env import load_env_settings
from common.env_reader import ConfigError
from common.mail import check_receivers, mailers
from tests.settings.envfiles import deployed_values

pytestmark = pytest.mark.fr("FR-032")
ROOT = Path(__file__).resolve().parents[2]
IMAGE = "ghcr.io/axllent/mailpit:v1.35.1"


def server(**values: object) -> dict[str, object]:
    email = dataclasses.replace(
        settings.TENDERSCOUT_ENV.notify.email,
        **({"host": "smtp.example.invalid"} | values),  # type: ignore[arg-type]
    )
    options: dict[str, object] = mailers(email)["default"]["OPTIONS"]
    return options


def test_a_mail_server_is_always_spoken_to_over_tls() -> None:
    starttls = server(port=587, user="bot", password="made-up")
    assert (starttls["use_tls"], starttls["use_ssl"]) == (True, False)
    assert (starttls["username"], starttls["password"]) == ("bot", "made-up")
    assert starttls["timeout"] == 60
    implicit = server(port=465)
    assert (implicit["use_tls"], implicit["use_ssl"]) == (False, True)


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1"])
def test_only_this_machine_needs_no_tls(host: str) -> None:
    local = server(host=host, port=1025)
    assert (local["use_tls"], local["use_ssl"]) == (False, False)


def test_the_channel_needs_someone_who_receives_it() -> None:
    env, config = settings.TENDERSCOUT_ENV, settings.TENDERSCOUT_CONFIG
    check_receivers(env, config)  # the channel is off
    email = dataclasses.replace(env.notify.email, alert_emails=())
    on = dataclasses.replace(env.notify, channels=("email",), email=email)
    with pytest.raises(ConfigError, match="ALERT_EMAILS"):
        check_receivers(dataclasses.replace(env, notify=on), config)


def test_staging_writes_to_the_local_catch_all(tmp_path: Path) -> None:
    notify = load_env_settings(deployed_values("staging", tmp_path)).notify
    assert "email" in notify.channels
    assert (notify.email.host, notify.email.port) == ("127.0.0.1", 1025)
    addresses = [notify.email.sender, *notify.email.alert_emails]
    assert len(addresses) > 1
    assert all(address.endswith(".invalid") for address in addresses)
    assert (notify.email.user, notify.email.password) == ("", "")


def test_production_has_no_mailbox_yet(tmp_path: Path) -> None:
    notify = load_env_settings(deployed_values("production", tmp_path)).notify
    assert "email" not in notify.channels


def test_the_catch_all_listens_on_this_machine_only() -> None:
    compose = (ROOT / "docker" / "compose.dev.yml").read_text(encoding="utf-8")
    service = yaml.safe_load(compose)["services"]["mailpit"]
    assert service["image"] == IMAGE
    assert service["container_name"] == "tenderscout-mailpit"
    assert service["ports"] == ["127.0.0.1:1025:1025", "127.0.0.1:8025:8025"]
    script = (ROOT / "tools" / "dev-mail.sh").read_text(encoding="utf-8")
    for line in (f"IMAGE={IMAGE}", "HOST=127.0.0.1", "SMTP_PORT=1025", "WEB_PORT=8025"):
        assert line in script
