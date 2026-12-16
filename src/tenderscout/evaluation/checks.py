"""What an evaluation says about the go-live checks A2, A5, A13 and A31 (blueprint §19.2).

`met` is about the numbers. `blockers` are the reasons why good numbers would still prove
nothing. Only a check with the target met and no blockers has passed.
"""

from __future__ import annotations

from dataclasses import dataclass

from tenderscout.evaluation.harness import Report, share
from tenderscout.evaluation.sources import NOT_CHECKED

SOFTWARE_RECALL, SOFTWARE_PRECISION = 0.95, 0.80  # A2
MANDATORY_RECALL = 0.80  # A5: owner's decision of 16 Dec 2026 (was 0.90)
METHOD_LABELS = 0.95  # A31
LABELLED_TITLES = 200  # blueprint §9.4
METHODS_NEEDED = 8  # A31


@dataclass(frozen=True)
class CheckResult:
    check: str
    value: str
    target: str
    met: bool
    blockers: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return self.met and not self.blockers


def percent(value: float | None) -> str:
    """Rounded down, so that 89.99% never reads as the 90% it did not reach."""
    return "not measured" if value is None else f"{int(value * 1000) / 10:g}%"


def _reaches(value: float | None, target: float) -> bool:
    return value is not None and value >= target


def go_live(report: Report) -> list[CheckResult]:
    return [_software(report), _mandatory(report), _citations(report), _methods(report)]


def _common_blockers(report: Report) -> tuple[str, ...]:
    unchecked = [f.tid for f in report.fixtures if not f.checked]
    blockers = []
    if unchecked:
        blockers.append(f"not checked by a person (§8.3.3): {', '.join(unchecked)}")
    if report.unanswered:
        blockers.append(f"no answer for {', '.join(report.unanswered)}")
    return tuple(blockers)


def _source_blockers(report: Report) -> tuple[str, ...]:
    return () if report.sources_checked else (f"{NOT_CHECKED}: no source packs",)


def _software(report: Report) -> CheckResult:
    pairs = [(r.fixture.is_software, r.answer.is_software) for r in report.results]
    hits = pairs.count((True, True))
    recall = share(hits, sum(expected for expected, _ in pairs))
    precision = share(hits, sum(bool(answered) for _, answered in pairs))
    return CheckResult(
        "A2",
        f"recall {percent(recall)}, precision {percent(precision)}",
        "recall ≥ 95%, precision ≥ 80%",
        _reaches(recall, SOFTWARE_RECALL) and _reaches(precision, SOFTWARE_PRECISION),
        (
            *_common_blockers(report),
            f"needs {LABELLED_TITLES} labelled titles (§9.4), not {len(pairs)} tenders",
        ),
    )


def _mandatory(report: Report) -> CheckResult:
    """The held-back tenders must reach the target too: prompts were written on the others."""
    total, held_back = report.recall(), report.recall(held_back=True)
    cited = not any(
        r.stage == "MANDATORY" for t in report.results for r in t.unverified
    )
    blockers = _common_blockers(report) + _source_blockers(report)
    return CheckResult(
        "A5",
        f"recall {percent(total)}, on the held-back tenders {percent(held_back)},"
        f" every item cited: {'yes' if cited and report.results else 'no'}",
        "≥ 80%, every item with page reference",
        _reaches(total, MANDATORY_RECALL)
        and _reaches(held_back, MANDATORY_RECALL)
        and cited,
        blockers,
    )


def _citations(report: Report) -> CheckResult:
    items = sum(len(t.answer.requirements) for t in report.results)
    verified = share(items - sum(len(t.unverified) for t in report.results), items)
    loose = sum(len(t.loose_numbers) for t in report.results)
    return CheckResult(
        "A13",
        f"{percent(verified)} of requirements cited, {loose} numbers without a source",
        "100%",
        _reaches(verified, 1.0) and not loose,
        (
            *_common_blockers(report),
            *_source_blockers(report),
            "covers the extracted requirements only; the draft comes with FR-054",
        ),
    )


def _methods(report: Report) -> CheckResult:
    right = sum(r.fixture.method_code == r.answer.method_code for r in report.results)
    labels = share(right, len(report.results))
    seen = len({r.fixture.method_code for r in report.results})
    too_few = (
        f"covers {seen} methods; the check needs at least {METHODS_NEEDED} methods"
    )
    return CheckResult(
        "A31",
        f"{percent(labels)} of method labels right",
        "≥ 95% on at least 8 methods",
        _reaches(labels, METHOD_LABELS),
        (*_common_blockers(report), *((too_few,) if seen < METHODS_NEEDED else ())),
    )
