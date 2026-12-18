"""What the isolated process does with one file. It imports nothing that knows a secret."""

from __future__ import annotations

import hashlib
import shutil
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, BinaryIO

from tenderscout.documents.archive import unpack
from tenderscout.documents.errors import DocumentError
from tenderscout.documents.filetype import FileType, detect
from tenderscout.documents.forms import read_forms
from tenderscout.documents.packs import PackFile, read_pack
from tenderscout.documents.programs import ProgramMissing
from tenderscout.documents.text import Content, Page, read_document
from tenderscout.parser import wire


def main(request: str, answer: str) -> None:
    """Its limits were set before it started (`isolated`)."""
    answer_file(Path(request), Path(answer), Path.cwd())


def answer_file(request: Path, answer: Path, work: Path) -> None:
    with TemporaryDirectory(dir=work) as name, answer.open("wb") as out:
        folder = Path(name)
        document = folder / "document"
        with request.open("rb") as file, document.open("wb") as copy:
            head = wire.read_head(file)
            shutil.copyfileobj(file, copy)
        try:
            _TASKS[head["task"]](document, folder, out, **head["options"])
        except DocumentError as error:
            problem = {"error": type(error).__name__, "message": str(error)}
            wire.write_head(out, problem)
        except ProgramMissing as error:
            wire.write_head(out, {"missing": str(error)})


def _result(out: BinaryIO, result: Any) -> None:
    wire.write_head(out, {"result": result})


def _read(document: Path, folder: Path, out: BinaryIO, *, as_forms: bool) -> None:
    """The text. In e-GP's own forms (`as_forms`) the answers it filled in are left out."""
    if as_forms and detect(document) is FileType.XLSX:
        forms = enumerate(read_forms(document), start=1)
        pages = [Page(number, form.text, title=form.sheet) for number, form in forms]
        content = Content(FileType.XLSX, pages)
    else:
        content = read_document(document, folder)
    _result(out, asdict(content))


def _forms(document: Path, _folder: Path, out: BinaryIO) -> None:
    _result(out, [asdict(form) for form in read_forms(document)])


def _pack(document: Path, folder: Path, out: BinaryIO) -> None:
    files = folder / "files"
    files.mkdir()
    pack = read_pack(document, files)
    packed = wire.PackedZip(pack.doc_family, [_packed(file) for file in pack.files])
    _result(out, asdict(packed))
    for file in pack.files:
        with file.member.path.open("rb") as source:
            shutil.copyfileobj(source, out)


def _packed(file: PackFile) -> wire.Packed:
    return wire.Packed(
        name=file.member.name,
        size=file.member.size,
        file_type=file.file_type,
        title=file.title,
        origin=file.origin,
        doc_type=file.doc_type,
        form_id=file.form_id,
        form_title=file.form_title,
    )


def _contents(document: Path, folder: Path, out: BinaryIO) -> None:
    """What is in a ZIP; null for any other file."""
    if detect(document) is not FileType.ZIP:
        _result(out, None)
        return
    files = folder / "files"
    files.mkdir()
    listed = []
    for member in unpack(document, files):
        with member.path.open("rb") as file:
            sha256 = hashlib.file_digest(file, "sha256").hexdigest()
        listed.append(asdict(wire.Listed(member.name, member.size, sha256)))
    _result(out, listed)


_TASKS: dict[str, Callable[..., None]] = {
    "read": _read,
    "forms": _forms,
    "pack": _pack,
    "contents": _contents,
}
