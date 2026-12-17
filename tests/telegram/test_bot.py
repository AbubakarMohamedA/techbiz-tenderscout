"""Who gets an answer, what it says, and the message for a finished FR."""

from __future__ import annotations

import logging
from dataclasses import replace
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import CommandError, call_command

from tenderscout.db.management.commands import telegram_bot as command
from tenderscout.db.models import Notification, TenderDecision
from tenderscout.telegram.api import TelegramError
from tenderscout.telegram.bot import HELP, UNKNOWN, Bot, find_owner
from tenderscout.telegram.progress import read_registers, summary
from tests.db.factories import make_tender
from tests.telegram.fake_api import (
    OWNER,
    STRANGER,
    FakeApi,
    gave,
    pressed,
    said,
)

pytestmark = [pytest.mark.fr("FR-043"), pytest.mark.django_db]


def register(folder: Path, name: str, *states: str) -> Path:
    path = folder / name
    path.write_text(
        "\n".join(
            f"##### FR-00{n}: Part {n}\n\n**Status:** {state} · **Release:** R1 · x\n"
            for n, state in enumerate(states, start=1)
        ),
        encoding="utf-8",
    )
    return path


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return register(tmp_path, "a.md", "DONE", "IN PROGRESS", "TODO", "BLOCKED")


def test_progress_takes_the_furthest_register(path: Path, tmp_path: Path) -> None:
    other = register(tmp_path, "b.md", "TODO", "DONE", "IN PROGRESS", "BLOCKED")
    text = summary(read_registers([path, other]))
    assert "R1: ▓▓▓▓▓░░░░░ 2 of 4 parts done" in text
    assert "Being built now:\n• FR-003 Part 3" in text
    assert "Blocked:\n• FR-004 Part 4" in text


def test_the_real_register_can_be_read() -> None:
    items = read_registers([command.REGISTER])
    assert len(items) == 77
    assert items["FR-001"].status == "DONE"


@pytest.mark.parametrize(
    ("text", "answer"),
    [("/start", HELP), ("/HELP@x_bot", HELP), ("/nothing", UNKNOWN), ("", UNKNOWN)],
)
def test_the_owner_gets_an_answer(path: Path, text: str, answer: str) -> None:
    api = FakeApi([said(text)])
    Bot(api, OWNER, [path]).step()
    assert api.sent == [(OWNER, answer)]


def test_buildprogress(path: Path) -> None:
    api = FakeApi([said("/buildprogress")])
    bot = Bot(api, OWNER, [path])
    bot.step()
    bot.step()
    assert "1 of 4 parts done" in api.sent[0][1]
    assert api.offsets == [0, 11]


def test_a_stranger_is_ignored_and_logged(
    path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    api = FakeApi([said("/buildprogress", STRANGER)])
    with caplog.at_level(logging.INFO, logger="tenderscout.telegram"):
        Bot(api, OWNER, [path]).step()
    assert api.sent == []
    assert "telegram.stranger_ignored" in caplog.text
    assert str(STRANGER) not in caplog.text


def test_groups_are_left_even_when_the_owner_writes(path: Path) -> None:
    api = FakeApi([said("/buildprogress", OWNER, "group"), {"update_id": 11}])
    Bot(api, OWNER, [path]).step()
    assert (api.sent, api.left) == ([], [OWNER])


def test_a_finished_fr_is_reported_once(path: Path, tmp_path: Path) -> None:
    api = FakeApi()
    bot = Bot(api, OWNER, [path])
    bot.step()
    assert api.sent == []
    register(tmp_path, "a.md", "DONE", "DONE", "TODO", "BLOCKED")
    bot.step()
    bot.step()
    assert len(api.sent) == 1
    assert api.sent[0][1].startswith("✅ FR-002 finished: Part 2")


def test_the_loop_survives_a_failure_but_not_a_refused_token(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    waits: list[float] = []
    monkeypatch.setattr("time.sleep", waits.append)
    failures: list[Exception] = [TelegramError(0), OSError(), TelegramError(401)]

    class Failing(FakeApi):
        def updates(self, offset: int) -> list[dict[str, Any]]:
            raise failures.pop(0)

    api = Failing()
    with pytest.raises(TelegramError):
        Bot(api, OWNER, [path]).run()
    assert api.sent[0][1].startswith("TenderScout is online.")
    assert waits == [30, 30]


def test_find_owner_needs_the_code() -> None:
    shown: list[str] = []

    class Typing(FakeApi):
        def updates(self, offset: int) -> list[dict[str, Any]]:
            code = shown[0].removeprefix("https://t.me/x_bot?start=")
            return [said("/start", STRANGER), said(f"/start {code}")]

    assert find_owner(Typing(), shown.append) == OWNER
    with pytest.raises(TimeoutError):
        find_owner(FakeApi([said("hello", STRANGER)]), shown.append, rounds=2)


def test_the_command(monkeypatch: pytest.MonkeyPatch, settings: Any) -> None:
    def use(**values: Any) -> None:
        env = settings.TENDERSCOUT_ENV
        telegram = replace(env.notify.telegram, **values)
        settings.TENDERSCOUT_ENV = replace(
            env, notify=replace(env.notify, telegram=telegram)
        )

    use(bot_token="", owner_user_id=None)
    with pytest.raises(CommandError, match="TOKEN_FILE is not set"):
        call_command("telegram_bot")
    use(bot_token="1:fake")
    with pytest.raises(CommandError, match="OWNER_USER_ID is not set"):
        call_command("telegram_bot")
    monkeypatch.setattr(command, "find_owner", lambda api, say: OWNER)
    out = StringIO()
    call_command("telegram_bot", "--find-owner", stdout=out)
    assert out.getvalue().strip() == str(OWNER)

    def refused(self: Bot) -> None:
        raise TelegramError(401)

    use(owner_user_id=OWNER)
    monkeypatch.setattr(Bot, "run", refused)
    with pytest.raises(CommandError, match="401"):
        call_command("telegram_bot")


# --- the listed test: the owner only ------------------------------------------------------------
@pytest.mark.parametrize("kind", ["command", "button", "file"])
def test_messages_from_anyone_but_the_owner_are_ignored_and_logged(
    path: Path, caplog: pytest.LogCaptureFixture, kind: str
) -> None:
    tender = make_tender()
    update = {
        "command": said(f"/pursue {tender.pk} secret words", STRANGER),
        "button": pressed(f"pursue:{tender.pk}", STRANGER),
        "file": gave("secret words.pdf", "/intake A/1", STRANGER),
    }[kind]
    api = FakeApi([update])
    with caplog.at_level(logging.INFO, logger="tenderscout.telegram"):
        Bot(api, OWNER, [path]).step()
    assert (api.sent, api.files, api.answered) == ([], [], [])
    assert not TenderDecision.objects.exists()
    assert "telegram.stranger_ignored" in caplog.text
    assert str(STRANGER) not in caplog.text
    assert "secret words" not in caplog.text


def test_a_button_in_a_group_does_nothing(path: Path) -> None:
    tender = make_tender()
    api = FakeApi([pressed(f"pursue:{tender.pk}", OWNER, "supergroup")])
    Bot(api, OWNER, [path]).step()
    assert (api.sent, api.left) == ([], [OWNER])
    assert not TenderDecision.objects.exists()


@pytest.mark.parametrize(("status", "left"), [("member", [-7]), ("left", [])])
def test_the_bot_leaves_a_group_as_soon_as_it_is_added(
    path: Path, status: str, left: list[int]
) -> None:
    joined = {
        "chat": {"id": -7, "type": "group"},
        "from": {"id": OWNER},
        "new_chat_member": {"status": status},
    }
    api = FakeApi([{"update_id": 5, "my_chat_member": joined}])
    Bot(api, OWNER, [path]).step()
    assert (api.sent, api.left) == ([], left)


def test_waiting_messages_go_out_with_each_round(path: Path) -> None:
    Notification.objects.create(
        channel="telegram", status="PENDING", payload={"text": "Claude is paused."}
    )
    api = FakeApi()
    Bot(api, OWNER, [path]).step()
    assert api.texts == ["Claude is paused."]


def test_an_old_button_still_works_when_its_spinner_cannot_be_stopped(
    path: Path,
) -> None:
    tender = make_tender()
    api = FakeApi([pressed(f"watch:{tender.pk}")])
    api.refuse = lambda method, what: (
        TelegramError(400) if method == "answer_button" else None
    )
    Bot(api, OWNER, [path]).step()
    assert TenderDecision.objects.get().decision == "WATCH"
    assert len(api.sent) == 1
