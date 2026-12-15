"""`make check` starts the local Redis (tools/dev-redis.sh), and the script, the compose file, the
CI service and the settings agree on it (ADR 0011)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from django.conf import settings

pytestmark = pytest.mark.fr("FR-007")

ROOT = Path(__file__).resolve().parents[2]
IMAGE = "public.ecr.aws/docker/library/redis:8.12.2-alpine"


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_make_check_starts_redis_before_pytest() -> None:
    recipe = _read("Makefile").split("\ncheck:", 1)[1].split("\n\n", 1)[0]
    assert recipe.index("tools/dev-redis.sh start") < recipe.index("/pytest")


def test_script_compose_file_and_ci_start_the_same_redis() -> None:
    script = _read("tools/dev-redis.sh")
    assert f"IMAGE={IMAGE}" in script
    assert "HOST=127.0.0.1" in script
    assert "PORT=6390" in script
    compose = yaml.safe_load(_read("docker/compose.dev.yml"))["services"]["redis"]
    ci = yaml.safe_load(_read(".github/workflows/ci.yml"))
    service = ci["jobs"]["checks"]["services"]["redis"]
    assert compose["image"] == IMAGE
    assert service["image"].startswith(f"{IMAGE}@sha256:")
    assert compose["ports"] == service["ports"] == ["127.0.0.1:6390:6379"]


def test_the_tests_use_a_redis_database_of_their_own() -> None:
    assert settings.QUEUE_REDIS_URL.endswith("/15")  # dev uses 0
    assert settings.CELERY_BROKER_URL == settings.QUEUE_REDIS_URL
