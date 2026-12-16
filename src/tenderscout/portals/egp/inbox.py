"""The upload folder of manual intake (§3.1.1). One folder per tender, with its files and a form:

    <upload folder>/<any name>/intake.txt       reference: NIRA/913/0463/2026-27
                                                supplied_by: bid-manager
                                                egp_tender_id: 41495      (optional)
                                                title: Lining of a canal  (optional)
    <upload folder>/<any name>/*                the files, as downloaded from e-GP

A folder that was taken in moves to `done/`, one that cannot be used to `refused/`, each with a
note beside it that says what happened. Links are never followed.
"""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path

from django.utils import timezone

from common.storage import ObjectStore
from tenderscout.portals.egp.manual import (
    Intake,
    IntakeFile,
    IntakeRefused,
    check_size,
    one_line,
    take_in,
)

FORM = "intake.txt"
MAX_FORM_BYTES = 10_000
KEYS = ("reference", "supplied_by", "egp_tender_id", "title")
DONE, REFUSED = "done", "refused"
NO_FORM = (
    "a tender reference is needed: put the files in a folder of their own with a file "
    f"{FORM} that gives reference and supplied_by"
)


@dataclass(frozen=True)
class InboxReport:
    taken: int
    refused: int
    lines: tuple[str, ...]  # one per folder, for the person who started it


def take_in_folder(inbox: Path, store: ObjectStore) -> InboxReport:
    """Take in every tender folder. A refused one does not stop the others; a failure of the
    storage or the database does, and leaves the folder for the next try."""
    taken = 0
    lines = []
    for entry in sorted(p for p in inbox.iterdir() if not p.name.startswith(".")):
        if entry.name in (DONE, REFUSED):
            continue
        is_folder = entry.is_dir() and not entry.is_symlink()
        try:
            if not is_folder:
                raise IntakeRefused(NO_FORM)
            result = take_in(_read(entry), store)
        except IntakeRefused as exc:
            note, where = f"refused: {exc}", REFUSED
        else:
            taken += 1
            where = DONE
            note = (
                f"tender {result.tender_id} {'added' if result.created else 'updated'}: "
                f"{result.stored} new files, {result.already_had} already there"
            )
        if is_folder:
            _move(entry, inbox / where, note)
        lines.append(f"{one_line(entry.name)}: {note}")
    return InboxReport(taken, len(lines) - taken, tuple(lines))


def _read(folder: Path) -> Intake:
    """The form and the files. Sizes are checked before anything is read."""
    names = sorted(n for n in os.listdir(folder) if not n.startswith("."))
    sizes = {name: _size(folder / name) for name in names}
    if FORM not in sizes:
        raise IntakeRefused(NO_FORM)
    form = _form(folder / FORM, sizes.pop(FORM))
    check_size(len(sizes), sum(sizes.values()))
    return Intake(
        tender_ref=form.get("reference"),
        supplied_by=form.get("supplied_by", ""),
        egp_tender_id=form.get("egp_tender_id"),
        title=form.get("title"),
        files=[IntakeFile(n, _bytes(folder / n, size)) for n, size in sizes.items()],
    )


def _size(path: Path) -> int:
    found = path.lstat()
    if not stat.S_ISREG(found.st_mode):
        raise IntakeRefused(
            f"{one_line(path.name)}: only plain files are taken, no folders or links"
        )
    return found.st_size


def _bytes(path: Path, size: int) -> bytes:
    """At most one byte more than was measured, and never through a link."""
    with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as file:
        data = file.read(size + 1)
    if len(data) != size:
        raise IntakeRefused(f"{one_line(path.name)} changed while it was read")
    return data


def _form(path: Path, size: int) -> dict[str, str]:
    """`name: value` lines. Every value stays text, so a reference 0463 keeps its zero."""
    if size > MAX_FORM_BYTES:
        raise IntakeRefused(f"{FORM} is too long")
    try:
        text = _bytes(path, size).decode("utf-8-sig")  # Notepad may add a mark in front
    except UnicodeDecodeError:
        raise IntakeRefused(f"{FORM} is not plain text (UTF-8)") from None
    form: dict[str, str] = {}
    for line in filter(None, map(str.strip, text.splitlines())):
        name, colon, value = line.partition(":")
        name = name.strip().lower()
        if not colon or name not in KEYS or name in form:
            raise IntakeRefused(
                f"{FORM}: cannot use the line {one_line(line)[:80]!r}. Give each of "
                f"{', '.join(KEYS)} at most once, as `reference: ABC/1/2026`"
            )
        form[name] = value.strip()
    return form


def _move(folder: Path, where: Path, note: str) -> None:
    """The note goes beside the folder: inside, it could overwrite an uploaded file."""
    where.mkdir(exist_ok=True)
    stamp = timezone.localtime().strftime("%Y%m%dT%H%M%S%f")
    target = where / f"{stamp}-{folder.name.replace('.', '_')[:60]}"
    folder.rename(target)
    with target.with_suffix(".txt").open("x", encoding="utf-8") as file:
        file.write(note + "\n")
