"""The worker's side: hands a file to the parser and checks what comes back (ADR 0052).

The parser works on hostile files, so it may have been taken over: its answer is data of a fixed
shape and size, or it is refused.
"""

from __future__ import annotations

import hashlib
import shutil
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, BinaryIO, cast

from django.conf import settings
from pydantic import TypeAdapter, ValidationError

from tenderscout.documents import errors
from tenderscout.documents.archive import MAX_BYTES, MAX_FILES, Member
from tenderscout.documents.errors import DocumentError, ParserStopped
from tenderscout.documents.filetype import FileType
from tenderscout.documents.forms import Form
from tenderscout.documents.packs import DocFamily, DocType, Origin, Pack, PackFile
from tenderscout.documents.programs import ProgramMissing
from tenderscout.documents.text import Content
from tenderscout.parser import isolated, wire

CONNECT_TIMEOUT_S = 10.0
_MAX_ANSWER = wire.MAX_HEAD + MAX_BYTES + 1024
_MAX_MESSAGE = 300

_CONTENT = TypeAdapter(Content)
_FORMS = TypeAdapter(list[Form])
_PACKED = TypeAdapter(wire.PackedZip)
_LISTED = TypeAdapter(list[wire.Listed] | None)


class ParserMissing(RuntimeError):
    """The parser container does not answer: not the document's fault."""


def read(data: bytes, *, as_forms: bool = False) -> Content:
    """The text of the file, page by page (`documents.text.read_document`). `as_forms`: it is
    one of e-GP's own forms, so the answers e-GP filled in are left out."""
    with _ask("read", data, as_forms=as_forms) as (result, _):
        return _checked(_CONTENT, result)


def read_forms(data: bytes) -> list[Form]:
    """Every sheet of a workbook (`documents.forms.read_forms`)."""
    with _ask("forms", data) as (result, _):
        return _checked(_FORMS, result)


def contents(data: bytes) -> list[wire.Listed] | None:
    """What is in a ZIP, without taking it out; None when it is none."""
    with _ask("contents", data) as (result, _):
        return _checked(_LISTED, result)


def read_pack(data: bytes, folder: Path) -> Pack:
    """Unpack a ZIP into the empty folder and label its files (`documents.packs.read_pack`)."""
    with _ask("pack", data) as (result, rest):
        packed = _checked(_PACKED, result)
        sizes = [one.size for one in packed.files]
        here = rest.tell()
        left = rest.seek(0, 2) - here
        rest.seek(here)
        if len(sizes) > MAX_FILES or min(sizes, default=0) < 0 or sum(sizes) != left:
            raise ParserStopped("the parser gave files of another size than it said")
        try:
            family = DocFamily(packed.doc_family) if packed.doc_family else None
            files = [
                _pack_file(one, folder / f"{number:04d}")
                for number, one in enumerate(packed.files, start=1)
            ]
        except ValueError as error:
            raise ParserStopped("the parser gave an unknown label") from error
        return Pack([_taken_out(file, rest) for file in files], family)


def _pack_file(one: wire.Packed, path: Path) -> PackFile:
    return PackFile(
        member=Member(one.name, path, one.size),
        sha256="",  # not the parser's word: see `_taken_out`
        file_type=FileType(one.file_type) if one.file_type else None,
        title=one.title,
        origin=Origin(one.origin),
        doc_type=DocType(one.doc_type),
        form_id=one.form_id,
        form_title=one.form_title,
    )


def _taken_out(file: PackFile, source: BinaryIO) -> PackFile:
    path = file.member.path
    wire.copy_exactly(source, path, file.member.size)
    with path.open("rb") as written:
        sha256 = hashlib.file_digest(written, "sha256").hexdigest()
    return PackFile(**(vars(file) | {"sha256": sha256}))


def _checked[T](shape: TypeAdapter[T], result: Any) -> T:
    try:
        return shape.validate_python(result)
    except ValidationError as error:
        # Without the cause: its message holds the document's text.
        count = error.error_count()
    raise ParserStopped(f"the parser gave an answer of another shape ({count})")


@contextmanager
def _ask(task: str, data: bytes, **options: Any) -> Iterator[tuple[Any, BinaryIO]]:
    """The result, and the open answer behind it."""
    with TemporaryDirectory(prefix="tenderscout-parse-") as name:
        work = Path(name)
        request, answer = work / "request", work / "answer"
        with request.open("wb") as file:
            wire.write_head(file, {"task": task, "options": options})
            file.write(data)
        address = settings.TENDERSCOUT_ENV.safety.parser_socket
        try:
            if address:
                _over_socket(address, request, answer)
            else:
                isolated.answer_request(request, answer, work)
            with answer.open("rb") as file:
                yield _result(wire.read_head(file)), file
        except (wire.BrokenMessage, FileNotFoundError) as error:
            raise ParserStopped("the parser gave no answer") from error


def _over_socket(address: str, request: Path, answer: Path) -> None:
    with socket.socket(socket.AF_UNIX) as parser:
        parser.settimeout(CONNECT_TIMEOUT_S)
        try:
            parser.connect(address)
        except OSError as error:
            raise ParserMissing("the parser does not answer on its socket") from error
        parser.settimeout(isolated.TIMEOUT_S + 60)
        try:
            with parser.makefile("rwb") as both, request.open("rb") as file:
                stream = cast(BinaryIO, both)
                wire.write_length(stream, request.stat().st_size)
                shutil.copyfileobj(file, stream)
                stream.flush()
                size = wire.read_length(stream, _MAX_ANSWER)
                wire.copy_exactly(stream, answer, size)
        except OSError as error:
            raise ParserStopped("the parser broke off") from error


def _result(head: dict[str, Any]) -> Any:
    if "result" in head:
        return head["result"]
    if "missing" in head:
        raise ProgramMissing(_words(head["missing"]))
    kind = getattr(errors, str(head.get("error")), None)
    message = _words(head.get("message"))
    if isinstance(kind, type) and issubclass(kind, DocumentError):
        raise kind(message)
    raise ParserStopped(message)


def _words(message: object) -> str:
    text = str(message)[:_MAX_MESSAGE]
    return "".join(c if c.isprintable() else " " for c in text)
