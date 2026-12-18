"""Malicious PDF and ZIP files are contained: nothing in them runs, writes outside its folder or
takes the worker down (§16, ADR 0052)."""

from __future__ import annotations

import json
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from tenderscout.db.models import AuditLog, DocChunk, Document
from tenderscout.documents import archive, programs
from tenderscout.documents.errors import (
    ArchiveFound,
    ArchiveRefused,
    ConversionFailed,
    ParserStopped,
)
from tenderscout.documents.pack_rows import store_pack
from tenderscout.documents.process import process_document
from tenderscout.parser import client, isolated
from tests.db.factories import make_document, make_tender
from tests.documents.store import MemoryStore
from tests.security.evil import evil_zips, pdf_with_actions

pytestmark = pytest.mark.fr("FR-048")

LETTER = Path(__file__).parents[1] / "fixtures/documents/invitation.docx"
COMPOSE = Path(__file__).parents[2] / "docker/compose.parser.yml"
EVIL_ZIPS = evil_zips(archive.MAX_FILES)


@pytest.fixture
def stack_memory() -> int:
    limit = str(yaml.safe_load(COMPOSE.read_text())["services"]["parser"]["mem_limit"])
    assert limit.endswith("g")
    return int(limit[:-1]) * 1024**3


def test_malicious_pdf_is_read_as_text_and_nothing_runs(tmp_path: Path) -> None:
    target = tmp_path / "it-ran"
    content = client.read(pdf_with_actions(target))
    assert "Invitation to tender" in content.pages[0].text
    assert not target.exists()


# A PDF bomb is played by a fake heavy parser: a real one, through OCR, once took 5.8 GB of the
# laptop's 7.6 GB. `bytearray` asks for address space without touching it, so no memory is used
# when the cap holds, and none when it is lifted.
_HEAVY = "bytearray(1024**3)"
_SMALL_CAP = 256 * 1024**2


def test_a_pdf_bomb_stops_the_parser_and_not_the_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(isolated, "MAX_MEMORY", _SMALL_CAP)
        patch.setattr(isolated, "_BOOT", _HEAVY)
        # Not "gave no answer": that is what a heavy parser without a cap ends with.
        with pytest.raises(ParserStopped, match="stopped while it read"):
            client.read(b"%PDF-1.7")
    assert client.read(LETTER.read_bytes()).pages


def test_the_memory_cap_holds_from_the_first_instruction(tmp_path: Path) -> None:
    command = [sys.executable, "-I", "-c", _HEAVY]
    programs.run(command, tmp_path)  # without a cap it can ask
    with pytest.raises(ConversionFailed):
        programs.run(command, tmp_path, max_memory=_SMALL_CAP)


def test_programs_the_parser_starts_get_the_same_cap(tmp_path: Path) -> None:
    """OCR and LibreOffice are started by the parser process: they inherit its cap."""
    child = f"import subprocess, sys; sys.exit(subprocess.run([sys.executable, '-c', '{_HEAVY}']).returncode)"
    with pytest.raises(ConversionFailed):
        programs.run(
            [sys.executable, "-I", "-c", child], tmp_path, max_memory=_SMALL_CAP
        )


def test_ocr_reads_one_page_at_a_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each OCR job is a process with the whole cap: one job keeps the sum in bounds."""
    seen: list[list[str]] = []
    monkeypatch.setattr(programs, "_find", lambda name: name)
    monkeypatch.setattr(programs, "run", lambda command, *_, **__: seen.append(command))
    programs.ocr(tmp_path / "in.pdf", tmp_path / "out.pdf", "--skip-text", tmp_path)
    [command] = seen
    assert command[command.index("--jobs") + 1] == "1"


def test_two_parser_processes_fit_in_the_container(stack_memory: int) -> None:
    """The container runs two documents at a time; each may use its whole cap."""
    assert 2 * isolated.MAX_MEMORY <= stack_memory


@pytest.mark.django_db
@pytest.mark.parametrize("data", EVIL_ZIPS.values(), ids=list(EVIL_ZIPS))
def test_malicious_zip_is_refused_whole(store: MemoryStore, data: bytes) -> None:
    row = make_document(make_tender(), portal="EGP")
    store.files[row.storage_key] = data
    with pytest.raises(ArchiveFound):
        process_document(row.pk)
    with pytest.raises(ArchiveRefused):
        store_pack(row.pk)
    assert list(store.files) == [row.storage_key]
    assert Document.objects.count() == 1
    assert AuditLog.objects.latest("id").details["outcome"] == "ArchiveRefused"


@pytest.mark.django_db
def test_a_parser_that_crashes_is_audited_and_the_worker_goes_on(
    store: MemoryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    crash = "import os, signal; os.kill(os.getpid(), signal.SIGSEGV)"
    monkeypatch.setattr(isolated, "_BOOT", crash)
    row = make_document(make_tender())
    store.files[row.storage_key] = b"%PDF-1.7"
    with pytest.raises(ParserStopped):
        process_document(row.pk)
    assert AuditLog.objects.latest("id").details["outcome"] == "ParserStopped"
    assert not DocChunk.objects.exists()


def test_a_parser_that_hangs_is_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(isolated, "_BOOT", "while True: pass")
    monkeypatch.setattr(isolated, "TIMEOUT_S", 0.5)
    with pytest.raises(ParserStopped):
        client.read(b"%PDF-1.7")


def test_the_parser_process_gets_no_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", "made-up-key")
    seen: list[Any] = []
    real = subprocess.Popen

    def popen(command: list[str], **options: Any) -> Any:
        seen.append((command, options["env"]))
        return real(command, **options)

    monkeypatch.setattr("subprocess.Popen", popen)
    assert client.read(LETTER.read_bytes()).pages
    [(command, environment)] = seen
    assert command[:2] == [sys.executable, "-I"]
    assert set(environment) == {"PATH", "HOME", "TMPDIR", "LANG"}


# What a parser that was taken over could answer.


def _answer(head: Any, files: bytes = b"") -> bytes:
    text = json.dumps(head).encode()
    return struct.pack("!Q", len(text)) + text + files


def _pack(**change: Any) -> bytes:
    file = {
        "name": "a.pdf", "size": 1, "file_type": None, "title": "a", "origin": "PE",
        "doc_type": "TOR", "form_id": None, "form_title": None,
    } | change  # fmt: skip
    return _answer({"result": {"doc_family": None, "files": [file]}}, b"x")


FORGED = {
    "nothing": b"",
    "no JSON": struct.pack("!Q", 4) + b"####",
    "a length beyond the file": struct.pack("!Q", 2**60) + b"{}",
    "another shape": _answer({"result": ["x"]}),
    "a list": _answer([]),
    "an unknown origin": _pack(origin="BOSS"),
    "fewer bytes than it says": _pack(size=9),
    "a negative size": _pack(size=-1),
    "too much": _pack(size=2**40),
    "bytes nobody announced": _pack(size=0),
}


@pytest.mark.parametrize("forged", FORGED.values(), ids=list(FORGED))
def test_a_forged_answer_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, forged: bytes
) -> None:
    def forge(_request: Path, answer: Path, _work: Path) -> None:
        answer.write_bytes(forged)

    monkeypatch.setattr(isolated, "answer_request", forge)
    with pytest.raises(ParserStopped):
        client.read_pack(b"PK", tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_an_honest_pack_answer_is_taken(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def forge(_request: Path, answer: Path, _work: Path) -> None:
        answer.write_bytes(_pack(name="../../a.pdf"))

    monkeypatch.setattr(isolated, "answer_request", forge)
    [file] = client.read_pack(b"PK", tmp_path).files
    assert file.member.path == tmp_path / "0001"  # never the name in the archive
    assert file.member.path.read_bytes() == b"x"
