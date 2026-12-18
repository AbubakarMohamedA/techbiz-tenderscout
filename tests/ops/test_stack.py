"""The Compose stack of blueprint §18.1, as podman-compose reads it (`config` merges the files; no
container is started). Staging is this laptop (owner's decision, 17 Dec 2026): published ports on
127.0.0.1 only."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import pytest
import yaml

pytestmark = pytest.mark.fr("FR-049")

ROOT = Path(__file__).resolve().parents[2]
DOCKER = ROOT / "docker"
APP = ("api", "worker-crawl", "worker-default", "worker-process", "worker-llm", "beat",
       "telegram", "metrics")  # fmt: skip
BLUEPRINT = {
    "postgres",
    "redis",
    "s3",
    "caddy",
    "prometheus",
    "grafana",
    "parser",
    "clamav",
}


def _merged(overlay: str) -> dict[str, Any]:
    compose = ROOT / ".venv/bin/podman-compose"
    if shutil.which("podman") is None:
        pytest.fail("podman is needed to read the stack (podman-compose calls it)")
    # podman needs a HOME that exists; a fresh checkout (CI) has no build/ folder.
    with tempfile.TemporaryDirectory() as home:
        out = subprocess.run(  # noqa: S603 - our pinned podman-compose
            [str(compose), "-p", "tenderscout-check", "--profile", "telegram", "-f", "docker/compose.stack.yml",
             "-f", f"docker/{overlay}", "config"],
            cwd=ROOT, capture_output=True, text=True, check=True, timeout=60,
            env={"PATH": "/usr/bin:/bin", "HOME": home, "TENDERSCOUT_SECRETS": "/s",
                 "TENDERSCOUT_IMAGE_TAG": "abc"},
        ).stdout  # fmt: skip
    loaded: dict[str, Any] = yaml.safe_load(out)
    return loaded


@pytest.fixture(scope="module")
def staging() -> dict[str, Any]:
    return _merged("compose.staging.yml")


@pytest.fixture(scope="module")
def prod() -> dict[str, Any]:
    return _merged("compose.prod.yml")


def _command(service: dict[str, Any]) -> str:
    command = service.get("command", "")
    return command if isinstance(command, str) else " ".join(command)


def test_the_stack_has_every_service_of_the_blueprint(
    staging: dict[str, Any], prod: dict[str, Any]
) -> None:
    assert set(APP) | BLUEPRINT == set(prod["services"])
    # Staging's e-mails go to a catch-all that delivers none (ADR 0038).
    assert set(APP) | BLUEPRINT | {"mailpit"} == set(staging["services"])


def test_workers_run_their_queues_with_the_blueprint_concurrency(
    staging: dict[str, Any],
) -> None:
    s = staging["services"]
    crawl = _command(s["worker-crawl"])
    assert crawl.startswith("xvfb-run")  # e-GP needs a visible window (ADR 0030)
    assert "-Q crawl -c 1" in crawl
    assert "-Q process -c 2" in _command(s["worker-process"])
    assert "-Q llm -c 4" in _command(s["worker-llm"])
    assert "-Q celery -c 1" in _command(s["worker-default"])
    assert "manage.py telegram_bot" in _command(s["telegram"])
    assert "gunicorn -c gunicorn.conf.py" in _command(s["api"])


def test_one_beat_with_its_schedule_on_a_volume(staging: dict[str, Any]) -> None:
    beat = staging["services"]["beat"]
    assert "-s /var/lib/tenderscout/celerybeat-schedule" in _command(beat)
    assert any(v.endswith(":/var/lib/tenderscout") for v in _volumes(beat))
    assert beat.get("deploy", {}).get("replicas", 1) == 1
    redis = _command(staging["services"]["redis"])
    assert "--maxmemory-policy noeviction" in redis  # ADR 0011
    assert "--appendonly yes" in redis


def _volumes(service: dict[str, Any]) -> list[str]:
    return [
        v if isinstance(v, str) else f"{v['source']}:{v['target']}"
        for v in service.get("volumes", [])
    ]


def test_documents_are_opened_by_the_parser_only(staging: dict[str, Any]) -> None:
    s = staging["services"]
    # Documents (queue process), bundles of the alerts (default queue) and /pack, /intake (bot).
    readers = {"worker-process", "worker-default", "telegram"}
    for name in APP:
        mounts = _volumes(s[name])
        has_socket = any(
            v.startswith(("parser-socket:", "tenderscout-check_parser-socket:"))
            for v in mounts
        )
        assert has_socket == (name in readers), name
        assert ("scanner" in s[name].get("networks", {})) == (name in readers), name
    assert s["parser"]["network_mode"] == "none"


def test_data_services_are_on_the_private_network_only(
    staging: dict[str, Any], prod: dict[str, Any]
) -> None:
    for stack in (staging, prod):
        for name in ("postgres", "redis", "s3", "worker-llm", "beat"):
            service = stack["services"][name]
            assert "ports" not in service, name
            assert "frontend" not in service.get("networks", {}), name
        # No way out of the private network: the database, Redis and S3 reach nothing outside.
        assert stack["networks"]["backend"]["internal"] is True
        for name in ("postgres", "redis", "s3"):
            assert set(stack["services"][name]["networks"]) == {"backend"}, name


def test_staging_publishes_on_127_0_0_1_only(staging: dict[str, Any]) -> None:
    published = {
        name: service["ports"]
        for name, service in staging["services"].items()
        if "ports" in service
    }
    assert set(published) == {"caddy", "grafana", "mailpit"}
    for ports in published.values():
        for port in ports:
            text = (
                port
                if isinstance(port, str)
                else f"{port['host_ip']}:{port['published']}"
            )
            assert text.startswith("127.0.0.1:"), text
            assert text.split(":")[1] not in {"5432", "5433"}


def test_production_publishes_80_and_443_through_caddy_only(
    prod: dict[str, Any],
) -> None:
    published = {n: s["ports"] for n, s in prod["services"].items() if "ports" in s}
    assert set(published) == {"caddy"}
    assert sorted(str(p).split(":")[-2] for p in published["caddy"]) == ["443", "80"]


def test_containers_are_named_for_their_stack(staging: dict[str, Any]) -> None:
    for name, service in staging["services"].items():
        assert service["container_name"] == f"tenderscout-staging-{name}", name


def test_secrets_are_mounted_read_only_and_never_in_the_environment(
    staging: dict[str, Any],
) -> None:
    for name in APP:
        service = staging["services"][name]
        assert "/s:/run/secrets/tenderscout:ro" in _volumes(service), name
        env = service.get("environment", {})
        for key, value in env.items() if isinstance(env, dict) else []:
            assert not re.search(r"KEY$|TOKEN$|SECRET$|PASSWORD$", key), (name, key)
            assert (
                value is None
                or "/run/secrets" in str(value)
                or not re.search("[A-Za-z0-9]{32,}", str(value))
            )
    pg = staging["services"]["postgres"]["environment"]
    assert pg["POSTGRES_PASSWORD_FILE"] == "/run/secrets/tenderscout/postgres_password"


def test_staging_reads_the_staging_settings(
    staging: dict[str, Any], prod: dict[str, Any]
) -> None:
    def env_files(stack: dict[str, Any], name: str) -> list[Path]:
        return [
            (DOCKER / path).resolve() for path in stack["services"][name]["env_file"]
        ]

    for name in APP:
        assert env_files(staging, name) == [ROOT / "config/environments/staging.env"]
        assert env_files(prod, name) == [ROOT / "config/environments/production.env"]


def test_third_party_images_are_pinned_by_digest(staging: dict[str, Any]) -> None:
    for name, service in staging["services"].items():
        if service["image"].startswith("localhost/tenderscout-"):
            assert service["image"].endswith(":abc"), name  # the commit being deployed
            continue
        if (
            name == "parser"
        ):  # built from docker/parser.Dockerfile by the deploy (FR-048)
            assert service["build"]["dockerfile"] == "docker/parser.Dockerfile"
            continue
        assert re.search(r"@sha256:[0-9a-f]{64}$", service["image"]), name


def test_app_images_are_built_from_the_three_dockerfiles(
    staging: dict[str, Any],
) -> None:
    s = staging["services"]
    assert s["worker-crawl"]["build"]["dockerfile"].endswith("Dockerfile.crawl")
    assert s["worker-llm"]["build"]["dockerfile"].endswith("Dockerfile.llm")
    for name in (
        "api",
        "worker-default",
        "worker-process",
        "beat",
        "telegram",
        "metrics",
    ):
        assert s[name]["image"] == "localhost/tenderscout-web:abc", name


def test_prometheus_shares_the_address_of_the_metrics_page(
    staging: dict[str, Any],
) -> None:
    """`manage.py metrics` listens on 127.0.0.1 only (ADR 0041)."""
    s = staging["services"]
    assert s["metrics"]["network_mode"] == "service:prometheus"
    config = yaml.safe_load((DOCKER / "prometheus.yml").read_text())
    targets = config["scrape_configs"][0]["static_configs"][0]["targets"]
    assert targets == ["127.0.0.1:9464"]


def test_caddy_overwrites_forwarded_headers_from_clients() -> None:
    lines = (DOCKER / "Caddyfile").read_text().splitlines()
    caddyfile = "\n".join(line for line in lines if not line.lstrip().startswith("#"))
    assert "reverse_proxy api:8000" in caddyfile
    assert (
        "trusted_proxies" not in caddyfile
    )  # so client X-Forwarded-* never reach Django


@pytest.mark.parametrize("name", ["web", "crawl", "llm"])
def test_app_images_install_hashed_and_run_as_a_user(name: str) -> None:
    text = (DOCKER / f"Dockerfile.{name}").read_text()
    assert (
        re.search(r"^USER 10002", text, re.M)
        or "FROM localhost/tenderscout-web" in text
    )
    assert not re.search(r"^(ARG|ENV) .*(KEY|TOKEN|SECRET|PASSWORD|_URL)", text, re.M)
    assert (
        re.search(r"^FROM \S+@sha256:[0-9a-f]{64}", text, re.M)
        or "ARG WEB_IMAGE" in text
    )
    if name == "web":
        assert "--require-hashes" in text
        # pg_dump and pg_restore of the server's version for the nightly backup (ADR 0053).
        assert "postgresql-client-16" in text


def test_the_llm_image_pins_the_claude_cli_by_version_and_hash() -> None:
    text = (DOCKER / "Dockerfile.llm").read_text()
    assert re.search(r"CLAUDE_CODE_VERSION=\d+\.\d+\.\d+", text)
    assert re.search(r"CLAUDE_CODE_SHA512=\S{40,}", text)
    assert "USER 10002" in text


def test_the_crawl_image_has_chromium_and_xvfb() -> None:
    text = (DOCKER / "Dockerfile.crawl").read_text()
    assert "playwright install --with-deps chromium" in text
    assert "xvfb" in text
    assert "USER 10002" in text
