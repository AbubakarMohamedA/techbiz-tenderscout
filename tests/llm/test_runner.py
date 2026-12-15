"""Running the queue: saved after every task, resumed after a crash, nothing done twice."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction

from tenderscout.db.models import LlmTask
from tenderscout.llm import kinds
from tenderscout.llm.errors import LlmError, Unavailable
from tenderscout.llm.kinds import Chunk
from tenderscout.llm.queue import MAX_ATTEMPTS, Priority, enqueue, release_interrupted
from tenderscout.llm.runner import drain, run_next
from tests.db.factories import make_tender
from tests.llm.conftest import NIGHT, Chunks, Clock, LlmEnv, statuses
from tests.llm.fake_client import Call, FakeClaude

pytestmark = [pytest.mark.fr("FR-005"), pytest.mark.django_db]


class WorkerKilled(BaseException):
    """Stands for a worker that dies in the middle of a call: nothing can handle it."""


def _queue_up(count: int, priority: Priority = Priority.NIGHTLY) -> list[LlmTask]:
    return [
        enqueue("EXTRACT", priority=priority, params={"n": n})[0] for n in range(count)
    ]


def _asked(fake_llm: FakeClaude) -> list[str]:
    return [call.user.removeprefix("Question ") for call in fake_llm.calls]


# Test: Task results are saved before the next task starts; a crash or restart resumes at the
# first unfinished task, with no duplicates (A41)
def test_a_result_is_saved_before_the_next_task_starts(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    seen: list[list[str | None]] = []

    def look_at_the_table(call: Call) -> str:
        seen.append(statuses())
        return '{"title": "ok"}'

    fake_llm.default = look_at_the_table
    _queue_up(3)
    assert drain() == 3
    assert seen == [
        ["RUNNING", "PENDING", "PENDING"],
        ["DONE", "RUNNING", "PENDING"],
        ["DONE", "DONE", "RUNNING"],
    ]


def test_the_row_holds_the_result_and_its_cost(queue: Chunks) -> None:
    enqueue("EXTRACT", priority=Priority.NIGHTLY)
    enqueue("DRAFT", priority=Priority.NIGHTLY)
    drain()
    extract, draft = LlmTask.objects.order_by("id")
    assert extract.output == {"title": "ok"}
    assert draft.output == {"text": '{"title": "ok"}'}
    assert (extract.tokens_in, extract.tokens_out) == (100, 10)
    assert str(extract.cost_usd) == "0.0100"
    assert extract.model == "claude-sonnet-5-5"
    assert extract.finished_at == NIGHT
    assert (extract.attempts, extract.error, extract.resume_after) == (1, None, None)


@pytest.mark.parametrize("restarted", [True, False])
def test_after_a_crash_the_first_unfinished_task_is_next_and_none_is_repeated(
    queue: Chunks, fake_llm: FakeClaude, clock: Clock, restarted: bool
) -> None:
    def die(call: Call) -> str:
        raise WorkerKilled

    _queue_up(4)
    fake_llm.script = ['{"title": "0"}', die]
    with pytest.raises(WorkerKilled):
        drain()
    assert statuses() == ["DONE", "RUNNING", "PENDING", "PENDING"]

    if restarted:
        assert release_interrupted() == 1
    else:  # another worker notices when the time for the call is over
        clock.move(hours=1)
    assert drain() == 3
    assert statuses() == ["DONE"] * 4
    assert _asked(fake_llm) == ["0", "1", "1", "2", "3"]


def test_a_running_task_is_not_taken_by_a_second_worker(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    def second_worker(call: Call) -> str:
        assert run_next() is False
        return '{"title": "ok"}'

    fake_llm.script = [second_worker]
    _queue_up(1)
    assert drain() == 1
    assert len(fake_llm.calls) == 1


def test_a_worker_that_comes_back_too_late_does_not_overwrite_the_result(
    queue: Chunks, fake_llm: FakeClaude, clock: Clock
) -> None:
    def too_slow(call: Call) -> str:
        clock.move(hours=1)
        assert run_next() is True  # another worker took over and finished
        return '{"title": "late"}'

    fake_llm.script = [too_slow, '{"title": "first"}']
    _queue_up(1)
    run_next()
    assert LlmTask.objects.get().output == {"title": "first"}


def test_the_database_refuses_a_second_row_for_the_same_input(queue: Chunks) -> None:
    (task,) = _queue_up(1)
    with pytest.raises(IntegrityError), transaction.atomic():
        LlmTask.objects.create(input_hash=task.input_hash)


def test_the_order_is_priority_then_closing_date(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    later, sooner = (
        make_tender(closing_at=NIGHT + timedelta(days=days)).pk for days in (20, 2)
    )
    for name, priority, tender_id in [
        ("training", Priority.TRAINING, None),
        ("website", Priority.WEBSITE, None),
        ("question", Priority.QUESTION, sooner),
        ("update", Priority.UPDATE, None),
        ("no date", Priority.NIGHTLY, None),
        ("later", Priority.NIGHTLY, later),
        ("sooner", Priority.NIGHTLY, sooner),
    ]:
        enqueue("EXTRACT", priority=priority, tender_id=tender_id, params={"n": name})
    drain()
    assert _asked(fake_llm) == [
        "sooner", "later", "no date", "update", "question", "website", "training",
    ]  # fmt: skip


def test_a_passing_fault_is_tried_again_later_and_does_not_hold_up_the_rest(
    queue: Chunks, fake_llm: FakeClaude, clock: Clock
) -> None:
    fake_llm.script = [Unavailable("overloaded")]
    _queue_up(2)
    drain()
    assert statuses() == ["PENDING", "DONE"]
    assert drain() == 0  # not at once
    clock.move(minutes=10)
    drain()
    assert statuses() == ["DONE", "DONE"]


def test_a_fault_that_does_not_pass_ends_the_task(
    queue: Chunks, fake_llm: FakeClaude, clock: Clock
) -> None:
    fake_llm.default = Unavailable("overloaded")
    _queue_up(1)
    for _ in range(MAX_ATTEMPTS + 3):
        drain()
        clock.move(hours=12)
    assert statuses() == ["FAILED"]
    assert len(fake_llm.calls) == MAX_ATTEMPTS


def test_a_task_that_kills_its_worker_every_time_is_given_up(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    def die(call: Call) -> str:
        raise WorkerKilled

    fake_llm.default = die
    _queue_up(1)
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(WorkerKilled):
            drain()
        release_interrupted()
    drain()
    assert statuses() == ["FAILED"]
    assert len(fake_llm.calls) == MAX_ATTEMPTS


@pytest.mark.parametrize("error", [LlmError("our words"), KeyError("page text")])
def test_a_task_that_cannot_succeed_fails_and_the_next_one_runs(
    queue: Chunks, fake_llm: FakeClaude, error: Exception
) -> None:
    fake_llm.script = [error]
    _queue_up(2)
    assert drain() == 2
    assert statuses() == ["FAILED", "DONE"]
    failed = LlmTask.objects.order_by("id")[0]
    assert "page text" not in str(failed.error)
    assert str(failed.error)


def test_tokens_of_a_rejected_answer_are_counted(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    fake_llm.default = "not json"
    _queue_up(1)
    drain()
    task = LlmTask.objects.get()
    assert (task.status, task.tokens_in, str(task.cost_usd)) == (
        "FAILED",
        200,
        "0.0200",
    )


def test_text_that_changed_while_waiting_is_read_as_it_is_now(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    queue[1] = Chunk(1, "Old")
    (task,) = enqueue("EXTRACT", priority=Priority.NIGHTLY, chunks=[1])
    queue[1] = Chunk(1, "New")
    drain()
    assert "New" in fake_llm.calls[0].user
    # The saved result belongs to the new text.
    (again,) = enqueue("EXTRACT", priority=Priority.NIGHTLY, chunks=[1])
    assert (again.pk, again.status) == (task.pk, "DONE")


def test_a_changed_text_that_is_already_queued_is_not_read_twice(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    queue[1] = Chunk(1, "Old")
    enqueue("EXTRACT", priority=Priority.NIGHTLY, chunks=[1])
    queue[1] = Chunk(1, "New")
    (second,) = enqueue("EXTRACT", priority=Priority.NIGHTLY, chunks=[1])
    drain()
    assert statuses() == ["FAILED", "DONE"]
    assert str(second.pk) in str(LlmTask.objects.order_by("id")[0].error)
    assert len(fake_llm.calls) == 1


def test_a_kind_this_worker_does_not_know_fails(
    queue: Chunks, monkeypatch: pytest.MonkeyPatch
) -> None:
    _queue_up(1)
    monkeypatch.setattr(kinds, "KINDS", {})
    drain()
    assert statuses() == ["FAILED"]


def test_with_claude_off_nothing_runs_and_nothing_is_lost(
    queue: Chunks, fake_llm: FakeClaude, llm_env: LlmEnv
) -> None:
    llm_env(production_mode="off")
    _queue_up(1)
    assert drain() == 0
    assert (statuses(), fake_llm.calls) == (["PENDING"], [])
