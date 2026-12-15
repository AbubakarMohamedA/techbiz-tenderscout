"""The report: recall with every miss named, unchecked fixtures apart, and no live call."""

from __future__ import annotations

import dataclasses
import datetime as dt
import socket
from pathlib import Path
from typing import Any, NoReturn

import pytest

from tenderscout.evaluation.answers import (
    Answer,
    AnswerError,
    RecordedAnswers,
    open_answers,
    parse_answer,
)
from tenderscout.evaluation.harness import Report, evaluate
from tenderscout.evaluation.model import Fixture
from tenderscout.evaluation.report import CheckResult, go_live, render
from tenderscout.evaluation.sources import MatchState
from tests.evaluation.conftest import perfect_answer, record

pytestmark = pytest.mark.fr("FR-075")


class EverythingFound:
    def find(self, tid: str, file: str, page: int | None, snippet: str) -> MatchState:
        return "EXACT"


class NothingFound:
    def find(self, tid: str, file: str, page: int | None, snippet: str) -> MatchState:
        return "NOT_FOUND"


def _checked(*fixtures: Fixture) -> tuple[Fixture, ...]:
    on = dt.date(2026, 12, 17)
    return tuple(
        dataclasses.replace(f, verified_by="A person", verified_on=on) for f in fixtures
    )


def _run(tmp_path: Path, *fixtures: Fixture, **kwargs: Any) -> Report:
    record(tmp_path / "rec", *(perfect_answer(f) for f in fixtures))
    return evaluate(
        fixtures,
        RecordedAnswers(tmp_path / "rec"),
        kwargs.get("sources", EverythingFound()),
    )


def _check(report: Report, name: str) -> CheckResult:
    return next(c for c in go_live(report) if c.check == name)


def test_the_recall_report_lists_each_missed_item_by_tender_and_code(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    fixture = by_tid["T15"]
    answer = perfect_answer(fixture)
    gone = [fixture.mandatory[0], fixture.mandatory[3]]
    kept = [
        item
        for item, r in zip(answer["requirements"], fixture.requirements, strict=True)
        if r not in gone
    ]
    record(tmp_path, answer | {"requirements": kept})
    report = evaluate([fixture], RecordedAnswers(tmp_path), EverythingFound())

    [result] = report.results
    assert [r.code for r in result.mandatory.missed] == [r.code for r in gone]
    total = len(fixture.mandatory)
    assert result.recall == pytest.approx((total - 2) / total)
    text = render(report)
    for requirement in gone:
        assert f"MISSED T15 {requirement.code}" in text
    assert f"{total - 2}/{total}" in text


def test_a_wrong_threshold_is_reported_apart_and_is_not_recall(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    fixture = by_tid["T20"]
    answer = perfect_answer(fixture)
    security = next(
        i for i in answer["requirements"] if i["requirement_type"] == "TENDER_SECURITY"
    )
    security["normalised"]["amount_kes"] = 9000
    record(tmp_path, answer)
    report = evaluate([fixture], RecordedAnswers(tmp_path), EverythingFound())
    [result] = report.results
    assert [e.code for e, _ in result.mandatory.wrong_threshold] == [security["code"]]
    total = len(fixture.mandatory)
    assert result.recall == pytest.approx((total - 1) / total)
    text = render(report)
    assert f"WRONG THRESHOLD T20 {security['code']}" in text
    assert "8000" in text and "9000" in text


def test_the_wording_of_held_back_tenders_is_not_shown(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    fixtures = [by_tid["T15"], by_tid["T21"]]
    record(tmp_path, *(perfect_answer(f) | {"requirements": []} for f in fixtures))
    text = render(evaluate(fixtures, RecordedAnswers(tmp_path), EverythingFound()))
    assert by_tid["T15"].mandatory[0].text[:40] in text
    for requirement in by_tid["T21"].mandatory:
        assert f"MISSED T21 {requirement.code}" in text
        if len(requirement.text) > 20:  # shorter ones can be part of a type name
            assert requirement.text[:40] not in text


def test_unchecked_fixtures_are_apart_and_cannot_pass_a_go_live_check(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    [checked] = _checked(by_tid["T15"])
    report = _run(tmp_path, checked, by_tid["T21"])
    text = render(report)
    assert "Checked by a person (1): T15" in text
    assert "Machine only, not checked by a person (1): T21" in text

    for check in go_live(report):
        assert not check.passed
        assert any("T21" in b and "person" in b for b in check.blockers)
    assert _check(report, "A5").met  # the numbers are good: only the person is missing
    assert "A5: CANNOT PASS" in text


def test_a_check_passes_only_with_checked_fixtures_and_the_target_met(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    fixtures = _checked(by_tid["T15"], by_tid["T21"])
    report = _run(tmp_path, *fixtures)
    assert _check(report, "A5").passed
    assert "A5: PASS" in render(report)

    record(tmp_path / "rec", perfect_answer(fixtures[0]) | {"requirements": []})
    report = evaluate(fixtures, RecordedAnswers(tmp_path / "rec"), EverythingFound())
    assert not _check(report, "A5").met
    assert "A5: NOT MET" in render(report)


def test_the_held_back_tenders_must_reach_the_target_on_their_own(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    good = _checked(*(f for f in by_tid.values() if not f.held_back))
    [poor] = _checked(by_tid["T12"])
    record(
        tmp_path,
        *(perfect_answer(f) for f in good),
        perfect_answer(poor) | {"requirements": []},
    )
    report = evaluate([*good, poor], RecordedAnswers(tmp_path), EverythingFound())
    assert (report.recall() or 0) >= 0.9
    assert report.recall(held_back=True) == 0
    assert not _check(report, "A5").met


def test_checks_that_need_more_than_these_tenders_say_so(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    report = _run(tmp_path, *_checked(*by_tid.values()))
    assert _check(report, "A5").passed
    assert any("200" in b for b in _check(report, "A2").blockers)
    assert any("8 methods" in b for b in _check(report, "A31").blockers)
    assert any("draft" in b for b in _check(report, "A13").blockers)


def test_citations_and_numbers_of_the_answers_are_checked(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    [fixture] = _checked(by_tid["T20"])
    report = _run(tmp_path, fixture, sources=NothingFound())
    assert not _check(report, "A13").met
    assert not _check(report, "A5").met  # "every item with page reference"
    assert "UNVERIFIED T20" in render(report)

    answer = perfect_answer(fixture)
    for item in answer["requirements"]:
        item["computed"] = []
        item["normalised"] = {"count": 987654}
    record(tmp_path / "rec", answer)
    report = evaluate([fixture], RecordedAnswers(tmp_path / "rec"), EverythingFound())
    assert not _check(report, "A13").met
    assert "987654" in render(report)


def test_an_item_without_a_citation_is_unverified(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    fixture = by_tid["T15"]
    answer = perfect_answer(fixture)
    for key in ("source_document", "source_page", "source_sheet", "source_snippet"):
        answer["requirements"][0][key] = None
    # Words without a page or a sheet cannot be looked up by a person.
    answer["requirements"][1]["source_page"] = None
    answer["requirements"][1]["source_sheet"] = None
    record(tmp_path, answer)
    report = evaluate([fixture], RecordedAnswers(tmp_path), EverythingFound())
    assert len(report.results[0].unverified) == 2


def test_without_source_packs_nothing_can_pass(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    report = _run(tmp_path, *_checked(by_tid["T15"]), sources=None)
    for name in ("A5", "A13"):
        check = _check(report, name)
        assert not check.passed
        assert any("CITATIONS NOT CHECKED" in b for b in check.blockers)


def test_software_and_method_answers_are_measured(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    fixtures = [by_tid["T15"], by_tid["T20"], by_tid["T21"], by_tid["T08"]]
    answers = {f.tid: perfect_answer(f) for f in fixtures}
    answers["T21"]["is_software"] = False  # missed
    answers["T20"]["is_software"] = True  # wrongly labelled
    answers["T15"]["method_code"] = "OPEN"
    record(tmp_path, *answers.values())
    report = evaluate(fixtures, RecordedAnswers(tmp_path), EverythingFound())
    assert "recall 50%" in _check(report, "A2").value
    assert "precision 50%" in _check(report, "A2").value
    assert _check(report, "A31").value.startswith("75%")
    text = render(report)
    assert "WRONG METHOD T15 expected RFQ, got OPEN" in text
    assert "NOT SEEN AS SOFTWARE T21" in text
    assert "WRONGLY SOFTWARE T20" in text


def test_a_tender_without_an_answer_is_named_and_blocks_the_checks(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    fixtures = _checked(by_tid["T15"], by_tid["T20"])
    record(tmp_path, perfect_answer(fixtures[0]))
    report = evaluate(fixtures, RecordedAnswers(tmp_path), EverythingFound())
    assert report.unanswered == ("T20",)
    assert not any(check.passed for check in go_live(report))
    assert "NO ANSWER (1): T20" in render(report)


def test_nothing_measured_is_not_a_pass(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    report = evaluate(_checked(by_tid["T15"]), RecordedAnswers(tmp_path), None)
    assert not any(check.met or check.passed for check in go_live(report))
    assert "not measured" in render(report)


def test_the_harness_runs_offline_on_recorded_answers(
    tmp_path: Path, by_tid: dict[str, Fixture], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("the harness opened a network connection")

    def live() -> NoReturn:
        raise AssertionError("the live source was built without the flag")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    record(tmp_path, perfect_answer(by_tid["T15"]))
    answers = open_answers(tmp_path, live_source=live)
    report = evaluate([by_tid["T15"]], answers, EverythingFound())
    assert report.recall() == 1


def test_live_answers_need_the_flag(tmp_path: Path, by_tid: dict[str, Fixture]) -> None:
    class Live:
        def answer(self, tid: str) -> Answer:
            return parse_answer(tid, perfect_answer(by_tid[tid]))

    assert isinstance(open_answers(tmp_path, live_source=Live), RecordedAnswers)
    assert isinstance(open_answers(tmp_path, live=True, live_source=Live), Live)
    with pytest.raises(AnswerError, match="FR-020"):
        open_answers(tmp_path, live=True)


def test_a_bad_recording_is_an_error(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    answers = RecordedAnswers(tmp_path)
    (tmp_path / "T15.json").write_text("{ not json")
    with pytest.raises(AnswerError, match="T15"):
        answers.answer("T15")
    good = perfect_answer(by_tid["T15"])
    record(tmp_path, good | {"method_code": "SOMETHING"})
    with pytest.raises(AnswerError, match="method_code"):
        answers.answer("T15")
    record(tmp_path, good)
    (tmp_path / "T20.json").write_text((tmp_path / "T15.json").read_text())
    with pytest.raises(AnswerError, match="T15"):  # another tender's answer
        answers.answer("T20")
