"""`/buildprogress` as §14.3 asks for it, and the same report every evening (Appendix J.4)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tenderscout.telegram.bot import Bot
from tenderscout.telegram.progress import read_registers, summary
from tests.telegram.fake_api import OWNER, FakeApi

pytestmark = [pytest.mark.fr("FR-043"), pytest.mark.django_db]
NAIROBI = ZoneInfo("Africa/Nairobi")


def register(folder: Path, *entries: tuple[str, str, int, int]) -> Path:
    """Entries of (status, depends on, ticked boxes, open boxes)."""
    path = folder / "register.md"
    path.write_text(
        "\n".join(
            f"##### FR-00{n}: Part {n}\n\n**Status:** {status} · **Release:** R1 · "
            f"**Blueprint:** §1 · **Depends on:** {needs} · **Go-live check:** none\n\n"
            + "- [x] done\n" * ticked
            + "- [ ] open\n" * left
            for n, (status, needs, ticked, left) in enumerate(entries, start=1)
        ),
        encoding="utf-8",
    )
    return path


class Clock:
    def __init__(self, monkeypatch: pytest.MonkeyPatch, day: int, hour: int) -> None:
        self.set(day, hour)
        monkeypatch.setattr("django.utils.timezone.localtime", lambda *_: self.now)

    def set(self, day: int, hour: int) -> None:
        self.now = datetime(2026, 12, day, hour, 5, tzinfo=NAIROBI)


def test_progress_has_the_overall_share_and_the_next_part(tmp_path: Path) -> None:
    path = register(
        tmp_path,
        ("DONE", "none", 4, 0),
        ("IN PROGRESS", "FR-001", 1, 3),
        ("TODO", "FR-001, FR-002", 0, 4),  # waits for FR-002
        ("TODO", "FR-001", 0, 4),
    )
    text = summary(read_registers([path]))
    assert "Overall: 31% of the checklist" in text  # 5 of 16
    assert "• FR-002 Part 2 (1 of 4)" in text
    assert "Next:\n• FR-004 Part 4" in text


def test_the_progress_is_sent_once_every_evening(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Clock(monkeypatch, day=17, hour=9)
    path = register(tmp_path, ("IN PROGRESS", "none", 1, 1))
    api = FakeApi()
    bot = Bot(api, OWNER, [path])
    bot.step()
    assert api.sent == []
    for day in (17, 18):
        clock.set(day, 18)
        bot.step()
        bot.step()
    assert len(api.sent) == 2
    assert all("build progress" in text for text in api.texts)


def test_a_start_in_the_evening_does_not_send_it_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The greeting has it already."""
    Clock(monkeypatch, day=17, hour=20)
    api = FakeApi()
    Bot(api, OWNER, [register(tmp_path, ("TODO", "none", 0, 1))]).step()
    assert api.sent == []


def test_nothing_is_sent_once_everything_is_built(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Clock(monkeypatch, day=17, hour=9)
    api = FakeApi()
    bot = Bot(api, OWNER, [register(tmp_path, ("DONE", "none", 1, 0))])
    clock.set(17, 18)
    bot.step()
    assert api.sent == []
