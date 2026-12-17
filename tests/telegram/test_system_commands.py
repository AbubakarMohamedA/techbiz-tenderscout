"""`/status`, `/rerun` and `/email` (§14.3)."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest
from celery import current_app
from django.utils import timezone
from kombu.exceptions import OperationalError
from redis import Redis

from tenderscout.db.models import (
    CrawlRun,
    LlmTask,
    Notification,
)
from tests.documents.queued import queued
from tests.telegram.fake_api import Ask, software

pytestmark = [
    pytest.mark.fr("FR-043"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("telegram_on", "redis_client"),
]


def test_status(ask: Ask, redis_client: Redis) -> None:
    now = timezone.now()
    CrawlRun.objects.create(
        portal="PPIP",
        mode="MAIN",
        started_at=now,
        status="HALTED",
        tenders_seen=120,
        tenders_new=3,
        docs_downloaded=5,
        errors=1,
        notes="HTTP 403",
    )
    LlmTask.objects.create(status="PENDING", input_hash="a" * 64)
    LlmTask.objects.create(
        status="DONE",
        input_hash="b" * 64,
        tokens_in=1000,
        tokens_out=20,
        finished_at=now,
    )
    Notification.objects.create(status="FAILED", channel="email")
    current_app.send_task("process.document", args=[1], queue="process")
    [answer] = ask("/status")
    assert "PPIP: HALTED" in answer
    assert "120 seen, 3 new" in answer
    assert "HTTP 403" in answer
    assert "e-GP: no run yet" in answer
    assert "process 1" in answer
    assert "1 pending" in answer
    assert "1,020 tokens" in answer
    assert "1 failed" in answer


def test_rerun_starts_one_portal(ask: Ask, redis_client: Redis) -> None:
    assert "/rerun ppip" in ask("/rerun")[0]
    assert "/rerun ppip" in ask("/rerun both")[0]
    ask("/rerun e-GP", "/rerun PPIP")
    assert queued(redis_client, "crawl") == [
        ("crawl.main_run", ["EGP"]),
        ("crawl.main_run", ["PPIP"]),
    ]
    CrawlRun.objects.create(portal="PPIP", status="RUNNING", started_at=timezone.now())
    assert "already" in ask("/rerun ppip")[0]
    assert len(queued(redis_client, "crawl")) == 2


def test_rerun_respects_the_egp_switch(
    ask: Ask, settings: Any, redis_client: Redis
) -> None:
    env = settings.TENDERSCOUT_ENV
    crawl = dataclasses.replace(env.crawl, egp_enabled=False)
    settings.TENDERSCOUT_ENV = dataclasses.replace(env, crawl=crawl)
    assert "switched off" in ask("/rerun egp")[0]
    assert "e-GP: switched off" in ask("/status")[0]
    assert queued(redis_client, "crawl") == []


def test_email_is_queued(ask: Ask, settings: Any, redis_client: Redis) -> None:
    tender = software()
    assert "switched off" in ask(f"/email {tender.pk}")[0]
    env = settings.TENDERSCOUT_ENV
    notify = dataclasses.replace(env.notify, channels=("telegram", "email"))
    settings.TENDERSCOUT_ENV = dataclasses.replace(env, notify=notify)
    ask(f"/email {tender.pk}")
    assert queued(redis_client, "celery") == [("notify.tender_email", [tender.pk])]


def test_without_the_job_queue_nothing_is_promised(
    ask: Ask, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*args: Any, **options: Any) -> None:
        raise OperationalError

    monkeypatch.setattr(current_app, "send_task", broken)
    assert "job queue does not answer" in ask("/rerun ppip")[0]
