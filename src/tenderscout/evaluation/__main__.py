"""`make evaluate`: check the golden fixtures and measure the bot's answers against them.

    python -m tenderscout.evaluation report [--live [--tenders T04,T08]]
    python -m tenderscout.evaluation import --analyses <folder with T*/analysis.json>

Exit code of `report`: 0 when the fixtures are sound and every go-live check passes, 1 when
not, 2 when it could not run. `--live` asks the bot's extractor through the Claude queue (FR-020),
which needs the database, Redis and Claude settings; `--tenders` limits it to those tenders and
reads the others from the recordings, where every live answer is written.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from common.env_reader import ConfigError
from tenderscout.evaluation.answers import AnswerError, AnswerSource, open_answers
from tenderscout.evaluation.fixtures import load_fixtures
from tenderscout.evaluation.harness import evaluate
from tenderscout.evaluation.importer import ImportRefused, import_analyses
from tenderscout.evaluation.model import Fixture, FixtureError
from tenderscout.evaluation.numbers import check_numbers, load_accepted
from tenderscout.evaluation.report import go_live, render
from tenderscout.evaluation.sources import (
    NOT_CHECKED,
    SourceFolder,
    SourcesMissing,
    check_citations,
)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return _import(args) if args.command == "import" else _report(args)
    except (
        AnswerError,
        ConfigError,
        FixtureError,
        ImportRefused,
        SourcesMissing,
    ) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


def _parser() -> argparse.ArgumentParser:
    folders = argparse.ArgumentParser(add_help=False)
    folders.add_argument("--golden", type=Path, default=Path("tests/golden"))
    folders.add_argument("--sources", type=Path, default=Path("data/golden-sources"))
    parser = argparse.ArgumentParser(prog="python -m tenderscout.evaluation")
    commands = parser.add_subparsers(dest="command", required=True)
    report = commands.add_parser("report", parents=[folders])
    report.add_argument(
        "--recordings", type=Path, default=Path("data/golden-recordings")
    )
    report.add_argument(
        "--live", action="store_true", help="ask Claude instead of reading recordings"
    )
    report.add_argument(
        "--tenders",
        type=lambda text: [t.strip() for t in text.split(",") if t.strip()],
        help="with --live: ask only these (T04,T08); read the others from the recordings",
    )
    importing = commands.add_parser("import", parents=[folders])
    importing.add_argument("--analyses", type=Path, required=True)
    return parser


def _import(args: argparse.Namespace) -> int:
    done = import_analyses(args.analyses, SourceFolder(args.sources), args.golden)
    print(f"Imported {len(done)}: {', '.join(done)}")
    return 0


def _report(args: argparse.Namespace) -> int:
    fixtures = load_fixtures(args.golden, include_held_back=True)
    known = {fixture.tid for fixture in fixtures}
    unknown = sorted(set(args.tenders or ()) - known)
    if unknown:
        raise AnswerError(f"not a golden fixture: {', '.join(unknown)}")
    answers = open_answers(
        args.recordings, live=args.live, live_source=lambda: _live_source(args)
    )
    sources, notice = _open_sources(args.sources)
    problems = _fixture_problems(fixtures, sources, args.golden)
    report = evaluate(fixtures, answers, sources)
    print(f"Fixtures: {len(fixtures)}, {len(problems)} problems")
    for line in [*notice, *(f"FIXTURE PROBLEM {p}" for p in problems)]:
        print(line)
    print(render(report))
    for line in notice:  # again at the end, where it is seen
        print(line)
    sound = not problems and not notice
    return 0 if sound and all(check.passed for check in go_live(report)) else 1


def _live_source(args: argparse.Namespace) -> AnswerSource:
    """The extractor needs Django; it is started only for a live run, with the settings that
    DJANGO_SETTINGS_MODULE names (`make evaluate LIVE=1` sets the dev settings)."""
    import django

    django.setup()
    from tenderscout.evaluation.live import LiveAnswers

    return LiveAnswers(args.sources, args.recordings, tenders=args.tenders)


def _open_sources(folder: Path) -> tuple[SourceFolder | None, list[str]]:
    try:
        return SourceFolder(folder), []
    except SourcesMissing as error:
        return None, [f"!!! {NOT_CHECKED}: {error}"]


def _fixture_problems(
    fixtures: Sequence[Fixture], sources: SourceFolder | None, golden: Path
) -> list[str]:
    accepted = load_accepted(golden)
    problems = [p for f in fixtures for p in check_numbers(f, accepted)]
    if sources is not None:
        for fixture in fixtures:
            problems += check_citations(fixture, sources, golden).problems
    return problems


if __name__ == "__main__":
    sys.exit(main())
