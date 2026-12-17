"""Every alert of blueprint §17.2 fires once, with the right words, to the owner and the System
Admin."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal

import pytest

from tenderscout.db.models import LlmTask
from tenderscout.llm import alerts as llm_alerts
from tenderscout.llm.errors import PauseReason
from tenderscout.llm.limits import Pause
from tenderscout.monitoring.alerts import topics_failed, words
from tenderscout.monitoring.checks import run_checks
from tenderscout.portals.alerts import halt, schema_drift
from tenderscout.portals.base import PortalStop, StopReason
from tenderscout.scheduling.runs import RunMode, portal_run
from tests.board.conftest import Clock
from tests.board.nights import at
from tests.monitoring.conftest import Llm
from tests.monitoring.nights import (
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


def portal_halted(_: Llm) -> None:
    all_well()
    with portal_run("PPIP", RunMode.MAIN) as run:
        halt(run, PortalStop(StopReason.BLOCKED, "HTTP 403 from /tenders"))


def drift(_: Llm) -> None:
    all_well()
    with portal_run("EGP", RunMode.MAIN) as run:
        schema_drift(run, ["page 1: data[1].close_at", "page 2: data[7].title"])


def zero_new(_: Llm) -> None:
    all_well("EGP")
    read("PPIP", "2026-12-16 00:00", tenders_new=0)
    read("PPIP", "2026-12-17 00:00", tenders_new=0)


def run_missed(_: Llm) -> None:
    all_well("PPIP")
    read("EGP", "2026-12-16 00:00")
    read("EGP", "2026-12-17 00:00", status="FAILED")


def extraction(_: Llm) -> None:
    all_well()
    for number in range(20):
        document_read(number, "ConversionFailed" if number < 3 else "READ")


def sending(_: Llm) -> None:
    all_well()
    message_row(2)
    message_row(1)


def budget(llm: Llm) -> None:
    all_well()
    llm(production_mode="full", auth_mode="api_key", daily_budget_usd=15.0)
    LlmTask.objects.create(
        status="DONE",
        input_hash="a" * 64,
        cost_usd=Decimal("15.2"),
        finished_at=at("2026-12-17 03:00"),
    )


def usage_limit(_: Llm) -> None:
    all_well()
    llm_alerts.paused(Pause(PauseReason.USAGE_LIMIT, at("2026-12-17 12:40")))


def topics(_: Llm) -> None:
    all_well()
    topics_failed()


CONDITIONS = [
    (
        portal_halted,
        "portal_halted",
        "⚠ PPIP halted: BLOCKED: HTTP 403 from /tenders. The bot stopped reading it for this"
        " run. Look at the portal yourself before you send /rerun.",
    ),
    (
        drift,
        "portal_schema_drift",
        "⚠ e-GP looks different: 2 records could not be read and were left out.\n"
        "- page 1: data[1].close_at\n- page 2: data[7].title",
    ),
    (
        zero_new,
        "portal_no_new_tenders",
        "⚠ PPIP gave no new tender since Wed 16 Dec 2026 00:00, and that was a working day."
        " The bot may be missing them: compare with the portal yourself.",
    ),
    (
        run_missed,
        "portal_run_missed",
        "⚠ e-GP was not read for more than 26 hours. The last successful run ended"
        " Wed 16 Dec 2026 00:30. /status shows the last run, /rerun egp reads it now.",
    ),
    (
        extraction,
        "documents_unreadable",
        "⚠ 3 of 20 documents (15%) could not be read between Wed 16 Dec 2026 07:00 and"
        " Thu 17 Dec 2026 07:00: 3 ConversionFailed.",
    ),
    (
        sending,
        "sending_failed",
        "⚠ E-mail: 1 message could not be sent, after 2 or more tries"
        " (SMTPServerDisconnected).",
    ),
    (
        budget,
        "llm_paused",
        "Claude daily budget of USD 15 (LLM_DAILY_BUDGET_USD) reached at 08:00."
        " 0 tasks waiting. Expected to resume about 00:00 on Fri 18 Dec.",
    ),
    (
        usage_limit,
        "llm_paused",
        "Claude usage limit reached at 08:00. 0 tasks waiting."
        " Expected to resume about 12:40.",
    ),
    (
        topics,
        "telegram_topics_failed",
        "⚠ Telegram topics: the nightly self-test could not post. The bot uses the fallback"
        " group until it can.",
    ),
]


# Test: Each alert condition in §17.2 fires once with the right message
@pytest.mark.parametrize(
    ("happens", "template", "text"),
    CONDITIONS,
    ids=[
        "portal halted",
        "schema drift",
        "zero new tenders",
        "run missed",
        "extraction failure rate",
        "notification failures",
        "llm budget",
        "llm usage limit",
        "telegram topics",
    ],
)
def test_each_condition_fires_once_with_the_right_message(
    happens: Callable[[Llm], None], template: str, text: str, llm: Llm
) -> None:
    happens(llm)
    run_checks()
    run_checks()
    rows = raised()
    assert [(r.channel, r.recipient) for r in rows] == [
        ("telegram", "OWNER"),
        ("email", "SYSTEM_ADMIN"),
    ]
    for row in rows:
        assert (row.template, row.status) == (template, "PENDING")
        assert words(row) == text


def test_nothing_is_said_when_all_is_well() -> None:
    all_well()
    document_read(1, "READ")
    run_checks()
    assert raised() == []


@pytest.mark.parametrize("happens", [portal_halted, drift, topics, usage_limit])
def test_the_same_thing_is_not_told_again_the_same_day(
    happens: Callable[[Llm], None], llm: Llm
) -> None:
    """PPIP is read every hour: the owner need not hear of one block 24 times."""
    happens(llm)
    happens(llm)
    assert len(raised()) == 2


@pytest.mark.parametrize("happens", [portal_halted, drift, topics])
def test_what_goes_on_the_next_day_is_told_again(
    happens: Callable[[Llm], None], llm: Llm, morning: Clock
) -> None:
    happens(llm)
    morning("2026-12-18 08:01")
    happens(llm)
    assert len(raised()) == 4


def test_another_reason_for_a_halt_is_told_at_once() -> None:
    for reason in (StopReason.BLOCKED, StopReason.CAPTCHA):
        with portal_run("PPIP", RunMode.MAIN) as run:
            halt(run, PortalStop(reason, "on /tenders"))
    assert len(raised("portal_halted")) == 4


def test_the_system_admin_hears_that_claude_resumed() -> None:
    """§17.2: "then a Resumed message when work restarts automatically"."""
    llm_alerts.paused(Pause(PauseReason.USAGE_LIMIT, at("2026-12-17 12:40")))
    llm_alerts.resumed(23)
    rows = raised("llm_resumed")
    assert [r.channel for r in rows] == ["telegram", "email"]
    assert {words(r) for r in rows} == {"Resumed at 08:00: 23 tasks remaining."}
