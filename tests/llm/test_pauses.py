"""Usage limits, budget stops and pacing: who waits, until when, and what the owner is told."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from tenderscout.db.models import LlmTask, Notification
from tenderscout.llm.errors import ClaudePaused, PauseReason
from tenderscout.llm.queue import Priority, enqueue
from tenderscout.llm.runner import drain, run_next
from tests.db.factories import make_tender
from tests.llm.conftest import EAT, NIGHT, Chunks, Clock, LlmEnv, alerts, statuses
from tests.llm.fake_client import Call, FakeClaude, Scripted

pytestmark = [pytest.mark.fr("FR-005"), pytest.mark.django_db]

RESET = datetime(2027, 1, 4, 6, 40, tzinfo=EAT)


def _usage_limit(resume_at: datetime | None = RESET) -> ClaudePaused:
    return ClaudePaused(PauseReason.USAGE_LIMIT, resume_at)


def _queue_up(count: int, priority: Priority = Priority.NIGHTLY) -> None:
    start = LlmTask.objects.count()
    for n in range(start, start + count):
        enqueue("EXTRACT", priority=priority, params={"n": n})


def _asked(fake_llm: FakeClaude) -> list[str]:
    return [call.user.removeprefix("Question ") for call in fake_llm.calls]


# Test: Usage-limit error pauses the queue and schedules a retry after the stated reset time
def test_a_usage_limit_pauses_the_queue_until_the_stated_time(
    queue: Chunks, fake_llm: FakeClaude, clock: Clock
) -> None:
    _queue_up(3)
    fake_llm.script = [_usage_limit()]
    drain()
    assert len(fake_llm.calls) == 1
    task = LlmTask.objects.order_by("id")[0]
    assert (task.status, task.resume_after) == ("WAITING_LIMIT", RESET)
    assert (task.error, task.attempts) == ("USAGE_LIMIT", 0)

    clock.now = RESET - timedelta(minutes=1)
    _queue_up(1)  # new work waits too
    assert drain() == 0
    assert len(fake_llm.calls) == 1

    clock.now = RESET
    assert drain() == 4
    assert statuses() == ["DONE"] * 4


def test_without_a_stated_time_it_looks_again_every_30_minutes(
    queue: Chunks, fake_llm: FakeClaude, clock: Clock
) -> None:
    _queue_up(2)
    fake_llm.script = [_usage_limit(None), _usage_limit(None)]
    drain()
    clock.move(minutes=29)
    assert drain() == 0
    clock.move(minutes=1)
    drain()  # still limited
    assert len(fake_llm.calls) == 2
    clock.move(minutes=30)
    assert drain() == 2
    assert "every 30 minutes" in alerts()[0]
    assert len(alerts()) == 2  # paused and resumed; the look in between is not news


# Test: Usage-limit hit mid-run → tasks marked WAITING_LIMIT, owner told the resume time, work
# resumes automatically after reset in priority order (A41)
def test_a_limit_in_the_middle_of_a_20_tender_run(
    queue: Chunks, fake_llm: FakeClaude, clock: Clock
) -> None:
    """Every tender closes one day before the one queued before it, so the last is first."""
    for n in range(20):
        closing = NIGHT + timedelta(days=30 - n)
        enqueue(
            "EXTRACT",
            priority=Priority.NIGHTLY,
            tender_id=make_tender(closing_at=closing).pk,
            params={"n": n},
        )
    script: list[Scripted] = ['{"title": "ok"}'] * 7
    fake_llm.script = [*script, _usage_limit()]
    drain()
    assert statuses().count("DONE") == 7
    assert statuses().count("WAITING_LIMIT") == 1
    assert alerts() == [
        "Claude usage limit reached at 02:14. 13 tasks waiting. "
        "Expected to resume about 06:40."
    ]

    clock.now = RESET + timedelta(minutes=1)
    enqueue("EXTRACT", priority=Priority.TRAINING, params={"n": "training"})
    drain()
    assert statuses() == ["DONE"] * 21
    asked = _asked(fake_llm)
    assert asked[7] == asked[8] == "12"  # the interrupted task comes first
    assert asked[9:] == [str(n) for n in range(11, -1, -1)] + ["training"]
    assert len(asked) == 22  # only the interrupted one was asked twice
    assert alerts()[1:] == ["Resumed at 06:41: 14 tasks remaining."]


def test_the_interrupted_task_goes_before_more_urgent_ones(
    queue: Chunks, fake_llm: FakeClaude, clock: Clock
) -> None:
    _queue_up(1, Priority.TRAINING)
    fake_llm.script = [_usage_limit()]
    drain()
    _queue_up(1, Priority.NIGHTLY)
    clock.now = RESET
    drain()
    assert _asked(fake_llm) == ["0", "0", "1"]


def test_workers_that_hit_the_limit_together_tell_the_owner_once(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    def another_worker_hits_it_first(call: Call) -> Exception:
        run_next()
        return _usage_limit()

    _queue_up(2)
    fake_llm.script = [another_worker_hits_it_first, _usage_limit()]
    run_next()
    assert statuses() == ["WAITING_LIMIT"] * 2
    assert len(alerts()) == 1


def test_a_weekly_limit_names_the_day_and_the_way_out(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    _queue_up(1)
    fake_llm.script = [_usage_limit(datetime(2027, 1, 7, 0, 1, tzinfo=EAT))]
    drain()
    assert alerts() == [
        "Claude usage limit reached at 02:14. 1 task waiting. "
        "Expected to resume about 00:01 on Thu 7 Jan. "
        "To go on sooner, switch to the API key (LLM_AUTH_MODE=api_key)."
    ]


def test_a_second_limit_with_a_much_later_reset_is_told(
    queue: Chunks, fake_llm: FakeClaude, clock: Clock
) -> None:
    _queue_up(1)
    fake_llm.script = [_usage_limit(), _usage_limit(RESET + timedelta(days=3))]
    drain()
    clock.now = RESET
    drain()
    assert len(alerts()) == 2
    assert "Thu 7 Jan" in alerts()[1]


def test_switching_to_the_api_key_ends_a_subscription_pause(
    queue: Chunks, fake_llm: FakeClaude, llm_env: LlmEnv
) -> None:
    _queue_up(2)
    fake_llm.script = [_usage_limit(RESET + timedelta(days=3))]
    drain()
    llm_env(auth_mode="api_key")
    assert drain() == 2


def test_alerts_wait_in_the_notification_table(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    _queue_up(1)
    fake_llm.script = [_usage_limit()]
    drain()
    rows = Notification.objects.order_by("id")
    assert [(row.template, row.status, row.channel) for row in rows] == [
        ("llm_paused", "PENDING", "telegram"),
        ("llm_paused", "PENDING", "email"),  # FR-047
    ]
    assert [row.sent_at for row in rows] == [None, None]
    # The senders know the people; no contact data here.
    assert [row.recipient for row in rows] == ["OWNER", "SYSTEM_ADMIN"]


def test_a_refused_credential_is_told_and_fails_no_task(
    queue: Chunks, fake_llm: FakeClaude, clock: Clock
) -> None:
    _queue_up(2)
    fake_llm.script = [ClaudePaused(PauseReason.ACCESS)]
    drain()
    assert statuses() == ["WAITING_LIMIT", "PENDING"]
    assert "could not be used" in alerts()[0]
    clock.move(minutes=30)
    assert drain() == 2


# Test: Daily budget exceeded → calls refused and owner alert raised (API mode)
def test_the_daily_budget_stops_the_calls_until_midnight(
    queue: Chunks, fake_llm: FakeClaude, llm_env: LlmEnv, clock: Clock
) -> None:
    llm_env(auth_mode="api_key", daily_budget_usd=1.0)
    fake_llm.cost = Decimal("0.5000")
    _queue_up(4)
    drain()
    assert len(fake_llm.calls) == 2
    assert statuses() == ["DONE", "DONE", "WAITING_LIMIT", "PENDING"]
    assert LlmTask.objects.order_by("id")[2].error == "DAILY_BUDGET"
    assert drain() == 0
    assert alerts() == [
        "Claude daily budget of USD 1 (LLM_DAILY_BUDGET_USD) reached at 02:14. "
        "2 tasks waiting. Expected to resume about 00:00 on Tue 5 Jan."
    ]
    clock.now = datetime(2027, 1, 4, 23, 59, tzinfo=EAT)
    assert drain() == 0
    clock.now = datetime(2027, 1, 5, 0, 0, tzinfo=EAT)
    assert drain() == 2


def test_a_raised_budget_counts_at_once(
    queue: Chunks, fake_llm: FakeClaude, llm_env: LlmEnv
) -> None:
    llm_env(auth_mode="api_key", daily_budget_usd=0.01)
    _queue_up(2)
    drain()
    assert len(fake_llm.calls) == 1
    llm_env(daily_budget_usd=100.0)  # the go-live night (§18.4.1)
    assert drain() == 1


def test_the_monthly_budget_stops_the_calls_until_the_next_month(
    queue: Chunks, fake_llm: FakeClaude, llm_env: LlmEnv, clock: Clock
) -> None:
    llm_env(auth_mode="api_key", daily_budget_usd=100.0, monthly_budget_usd=0.01)
    _queue_up(2)
    drain()
    assert len(fake_llm.calls) == 1
    waiting = LlmTask.objects.order_by("id")[1]
    assert waiting.error == "MONTHLY_BUDGET"
    assert waiting.resume_after == datetime(2027, 2, 1, tzinfo=EAT)
    clock.now = datetime(2027, 2, 1, tzinfo=EAT)
    assert drain() == 1


def test_failed_answers_count_towards_the_budget(
    queue: Chunks, fake_llm: FakeClaude, llm_env: LlmEnv
) -> None:
    llm_env(auth_mode="api_key", daily_budget_usd=0.02)
    fake_llm.default = "not json"
    _queue_up(2)
    drain()
    assert statuses() == ["FAILED", "WAITING_LIMIT"]


def test_the_budget_does_not_apply_to_the_subscription(
    queue: Chunks, llm_env: LlmEnv
) -> None:
    llm_env(auth_mode="subscription", daily_budget_usd=0.0)
    _queue_up(2)
    assert drain() == 2


def test_tasks_are_spaced(queue: Chunks, llm_env: LlmEnv) -> None:
    llm_env(min_seconds_between_tasks=0.4)
    _queue_up(2)
    assert run_next() is True
    assert run_next() is False  # not yet, for any worker
    assert drain() == 1  # waits for its turn


def test_the_cap_per_window_holds_training_back_but_not_the_nightly_run(
    queue: Chunks, fake_llm: FakeClaude, llm_env: LlmEnv, clock: Clock
) -> None:
    llm_env(max_tasks_per_window=2)
    _queue_up(3, Priority.TRAINING)
    assert drain() == 2
    _queue_up(1, Priority.NIGHTLY)
    assert drain() == 1
    assert _asked(fake_llm)[-1] == "3"
    clock.move(hours=5, minutes=1)
    assert drain() == 1
    assert statuses() == ["DONE"] * 4
