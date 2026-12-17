"""When each check of §17.2 fires, and when it does not."""

from __future__ import annotations

import dataclasses
from datetime import datetime
from decimal import Decimal
from typing import Any

import pytest

from tenderscout.db.models import LlmTask
from tenderscout.llm import alerts as llm_alerts
from tenderscout.monitoring import checks
from tenderscout.monitoring.alerts import words
from tenderscout.monitoring.checks import run_checks
from tests.board.conftest import Clock
from tests.board.nights import at
from tests.monitoring.conftest import Llm
from tests.monitoring.nights import (
    PORTALS,
    all_well,
    document_read,
    message_row,
    raised,
    read,
)

pytestmark = [
    pytest.mark.fr("FR-047"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("both_on", "redis_client", "morning"),
]

MISSED, ZERO = "portal_run_missed", "portal_no_new_tenders"
UNREADABLE, SENDING = "documents_unreadable", "sending_failed"
INSTALLED_AT = checks.installed_at  # before the fixture replaces it


# --- run missed ---------------------------------------------------------------------------------
def test_a_run_is_missed_after_26_hours_and_not_before(morning: Clock) -> None:
    all_well()  # the last runs ended on 17 December at 00:30
    morning("2026-12-18 02:29")
    run_checks()
    assert raised(MISSED) == []
    morning("2026-12-18 02:31")
    run_checks()
    assert len(raised(MISSED)) == 4  # two portals, two channels


def test_an_outage_is_told_once_and_a_new_one_again(morning: Clock) -> None:
    all_well()
    morning("2026-12-18 09:00")
    run_checks()
    morning("2026-12-19 09:00")
    run_checks()
    assert len(raised(MISSED)) == 4  # still the same outage
    for portal in PORTALS:
        read(portal, "2026-12-19 10:00")
    morning("2026-12-21 09:00")
    run_checks()
    assert len(raised(MISSED)) == 8


@pytest.mark.parametrize(
    "values",
    [{"status": "HALTED"}, {"status": "SKIPPED"}, {"mode": "ONE_TENDER"}],
    ids=["halted", "skipped", "one tender"],
)
def test_only_a_whole_successful_run_counts(values: dict[str, str]) -> None:
    all_well("PPIP")
    read("EGP", "2026-12-15 00:00")
    read("EGP", "2026-12-17 00:00", **values)
    run_checks()
    assert len(raised(MISSED)) == 2


def test_a_portal_that_was_never_read_is_told() -> None:
    all_well("PPIP")
    run_checks()
    [owner, _] = raised(MISSED)
    assert words(owner).startswith("⚠ e-GP was never read successfully.")


def test_a_new_installation_gets_its_first_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checks, "installed_at", lambda: at("2026-12-17 07:00"))
    run_checks()
    assert raised() == []


def test_the_installation_is_as_old_as_its_first_migration() -> None:
    assert INSTALLED_AT().tzinfo is not None


def test_a_portal_that_is_switched_off_is_not_missed(settings: Any) -> None:
    env = settings.TENDERSCOUT_ENV
    crawl = dataclasses.replace(env.crawl, egp_enabled=False)
    settings.TENDERSCOUT_ENV = dataclasses.replace(env, crawl=crawl)
    all_well("PPIP")
    run_checks()
    assert raised() == []


# --- zero new tenders ---------------------------------------------------------------------------
def test_zero_new_tenders_waits_until_the_night_is_over(morning: Clock) -> None:
    """What was published on Wednesday may only be found in the night after it."""
    all_well("EGP")
    read("PPIP", "2026-12-16 00:00", tenders_new=0)
    morning("2026-12-17 06:59")
    run_checks()
    assert raised(ZERO) == []
    read("PPIP", "2026-12-17 05:00")
    morning("2026-12-17 07:00")
    run_checks()
    assert raised(ZERO) == []


def test_a_day_off_without_tenders_is_normal(morning: Clock) -> None:
    for portal in PORTALS:
        read(portal, "2026-12-26 12:00", tenders_new=0)  # Saturday, Boxing Day
        read(portal, "2026-12-27 00:00", tenders_new=0)
    morning("2026-12-27 08:00")
    run_checks()
    assert raised(ZERO) == []


def test_a_portal_that_was_not_read_has_no_zero() -> None:
    """Nobody looked, so nothing can be said: "Run missed" covers it."""
    all_well("EGP")
    read("PPIP", "2026-12-16 00:00", status="FAILED", tenders_new=0)
    run_checks()
    assert raised(ZERO) == []


def test_zero_on_the_next_working_day_is_told_again(morning: Clock) -> None:
    all_well("EGP")
    read("EGP", "2026-12-18 00:00")
    for night in ("2026-12-16", "2026-12-17", "2026-12-18"):
        read("PPIP", f"{night} 00:00", tenders_new=0)
    run_checks()
    morning("2026-12-18 08:00")
    run_checks()
    assert len(raised(ZERO)) == 4


# --- documents ----------------------------------------------------------------------------------
def test_ten_percent_is_still_accepted() -> None:
    all_well()
    for number in range(10):
        document_read(number, "ArchiveRefused" if number == 0 else "READ")
    run_checks()
    assert raised(UNREADABLE) == []


def test_each_document_counts_once_by_its_last_reading() -> None:
    all_well()
    document_read(1, "SENT")  # handed to the processor: not a reading
    document_read(1, "ConversionFailed")
    document_read(1, "READ")
    document_read(2, "PACK_READ")
    run_checks()
    assert raised(UNREADABLE) == []
    document_read(3, "ConversionFailed")
    document_read(3, "SENT")
    run_checks()
    [owner, _] = raised(UNREADABLE)
    assert "1 of 3 documents (33%)" in words(owner)


def test_what_failed_before_or_after_the_day_does_not_count() -> None:
    all_well()
    document_read(1, "ConversionFailed", "2026-12-16 06:59")
    document_read(2, "ConversionFailed", "2026-12-17 07:00")
    run_checks()
    assert raised(UNREADABLE) == []


# --- sending ------------------------------------------------------------------------------------
def test_a_broken_mail_server_is_told_once_a_day(morning: Clock) -> None:
    all_well()
    message_row(2)
    run_checks()
    message_row(3)
    run_checks()
    assert len(raised(SENDING)) == 2
    for portal in PORTALS:
        read(portal, "2026-12-18 00:00")
    morning("2026-12-18 08:00")
    run_checks()
    assert len(raised(SENDING)) == 4  # the second message was not told yet
    for portal in PORTALS:
        read(portal, "2026-12-19 00:00")
    morning("2026-12-19 08:00")
    run_checks()
    assert len(raised(SENDING)) == 4


def test_each_channel_is_told_by_itself() -> None:
    all_well()
    message_row(2)
    message_row(2, channel="telegram", error="TelegramError 400", status="FAILED")
    run_checks()
    texts = [words(row) for row in raised(SENDING)]
    assert len(texts) == 4
    assert sum(text.startswith("⚠ Telegram: 1 message") for text in texts) == 2


def test_a_message_that_went_in_the_end_is_no_failure() -> None:
    all_well()
    message_row(2, status="SENT", error=None)
    message_row(2, status="UNKNOWN")  # interrupted: the owner is told of it elsewhere
    run_checks()
    assert raised(SENDING) == []


def test_the_alert_about_sending_does_not_raise_itself() -> None:
    all_well()
    message_row(3, template=SENDING, recipient="NOBODY")
    run_checks()
    assert raised(SENDING) == []


# --- budget -------------------------------------------------------------------------------------
def _spent(usd: str, when: str) -> None:
    LlmTask.objects.create(
        status="DONE",
        input_hash=f"{LlmTask.objects.count():064}",
        cost_usd=Decimal(usd),
        finished_at=at(when),
    )


def test_the_budget_is_told_once_a_day(llm: Llm, morning: Clock) -> None:
    all_well()
    llm(production_mode="full", auth_mode="api_key", daily_budget_usd=15.0)
    _spent("16", "2026-12-17 03:00")
    run_checks()
    # A call that was under way when the budget ran out was answered after it.
    llm_alerts.resumed(1)
    run_checks()
    assert len(raised("llm_paused")) == 2
    _spent("16", "2026-12-18 03:00")
    morning("2026-12-18 08:00")
    run_checks()
    assert len(raised("llm_paused")) == 4


@pytest.mark.parametrize(
    "values",
    [
        {"auth_mode": "subscription", "production_mode": "full"},
        {"auth_mode": "api_key", "production_mode": "off"},
    ],
    ids=["subscription", "off"],
)
def test_no_budget_alert_without_paid_calls(llm: Llm, values: dict[str, str]) -> None:
    all_well()
    llm(daily_budget_usd=1.0, **values)
    _spent("5", "2026-12-17 03:00")
    run_checks()
    assert raised() == []


# --- all together -------------------------------------------------------------------------------
def test_a_check_that_breaks_does_not_stop_the_others(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(now: datetime) -> None:
        raise RuntimeError

    monkeypatch.setattr(checks, "CHECKS", (broken, *checks.CHECKS))
    read("EGP", "2026-12-15 00:00")
    run_checks()
    assert raised(MISSED) != []
