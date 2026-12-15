"""The evaluation as text: every miss by tender and code, then the go-live checks.

The words of held-back tenders are not printed: whoever improves a prompt reads this report.
"""

from __future__ import annotations

from collections.abc import Iterator

from tenderscout.evaluation.checks import CheckResult as CheckResult
from tenderscout.evaluation.checks import go_live as go_live
from tenderscout.evaluation.checks import percent
from tenderscout.evaluation.harness import Report, TenderResult
from tenderscout.evaluation.model import Fixture, Requirement
from tenderscout.evaluation.normalise import thresholds


def render(report: Report) -> str:
    return "\n".join([*_groups(report), *_details(report), *_checks(report)])


def _groups(report: Report) -> Iterator[str]:
    checked = [f for f in report.fixtures if f.checked]
    machine_only = [f for f in report.fixtures if not f.checked]
    yield f"Checked by a person ({len(checked)}): {_names(checked)}"
    yield from _table(report, checked)
    yield (
        f"Machine only, not checked by a person ({len(machine_only)}):"
        f" {_names(machine_only)}"
    )
    yield from _table(report, machine_only)
    if report.unanswered:
        yield f"NO ANSWER ({len(report.unanswered)}): {', '.join(report.unanswered)}"
    if report.results:
        found = sum(r.found for r in report.results)
        expected = sum(r.expected for r in report.results)
        yield (
            f"All measured tenders: mandatory {found}/{expected},"
            f" recall {percent(report.recall())}, precision {percent(report.precision())}"
        )


def _names(fixtures: list[Fixture]) -> str:
    return ", ".join(f.tid for f in fixtures) or "none"


def _table(report: Report, fixtures: list[Fixture]) -> Iterator[str]:
    tids = {f.tid for f in fixtures}
    for r in report.results:
        if r.tid in tids:
            yield (
                f"  {r.tid}{' (held back)' if r.fixture.held_back else ''}:"
                f" mandatory {r.found}/{r.expected} ({percent(r.recall)}),"
                f" {len(r.mandatory.wrong_threshold)} wrong thresholds,"
                f" {len(r.mandatory.extra)} not expected"
            )


def _details(report: Report) -> Iterator[str]:
    for result in report.results:
        yield from _requirement_lines(result)
        yield from _label_lines(result)


def _requirement_lines(result: TenderResult) -> Iterator[str]:
    def words(requirement: Requirement) -> str:
        if result.fixture.held_back:
            return "(held back: wording not shown)"
        return requirement.text[:100]

    tid = result.tid
    for r in result.mandatory.missed:
        yield f"MISSED {tid} {r.code} [{r.requirement_type}, lot {r.lot_no}] {words(r)}"
    for expected, found in result.mandatory.wrong_threshold:
        yield (
            f"WRONG THRESHOLD {tid} {expected.code} [{expected.requirement_type}]"
            f" expected {_values(expected)}, got {_values(found)}"
        )
    for r in result.unverified:
        yield f"UNVERIFIED {tid} {r.code} [{r.requirement_type}] citation not found"
    for r, key, number in result.loose_numbers:
        yield f"NUMBER WITHOUT SOURCE {tid} {r.code} {key} = {number!r}"


def _values(requirement: Requirement) -> str:
    values = thresholds(requirement.normalised)
    return (
        "; ".join(
            f"{name} {' or '.join(sorted(_plain(v) for v in options))}"
            for name, options in sorted(values.items())
        )
        or "nothing"
    )


def _plain(value: float | str) -> str:
    return value if isinstance(value, str) else f"{value:.12g}"


def _label_lines(result: TenderResult) -> Iterator[str]:
    expected, got = result.fixture, result.answer
    if expected.method_code != got.method_code:
        yield (
            f"WRONG METHOD {result.tid} expected {expected.method_code},"
            f" got {got.method_code}"
        )
    if expected.is_software and not got.is_software:
        yield f"NOT SEEN AS SOFTWARE {result.tid}"
    if got.is_software and not expected.is_software:
        yield f"WRONGLY SOFTWARE {result.tid}"


def _checks(report: Report) -> Iterator[str]:
    yield "Go-live checks:"
    for check in go_live(report):
        if check.passed:
            verdict = "PASS"
        else:
            verdict = "CANNOT PASS" if check.met else "NOT MET"
        yield f"  {check.check}: {verdict}. {check.value} (target {check.target})"
        for blocker in check.blockers:
            yield f"      blocked: {blocker}"
