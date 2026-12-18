"""How requests and answers are written: the length of a JSON text, that text, then bytes of files.
The side that reads does not trust the side that wrote."""

from __future__ import annotations

import json
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO

MAX_HEAD = 200 * 1024 * 1024  # the text of a very long document
BLOCK = 1024 * 1024
_LENGTH = struct.Struct("!Q")


class BrokenMessage(Exception):
    """Cut off, too long or not JSON."""


@dataclass(frozen=True)
class Packed:
    """One file of an unpacked ZIP; its bytes follow in the same order."""

    name: str
    size: int
    file_type: str | None
    title: str
    origin: str
    doc_type: str
    form_id: str | None
    form_title: str | None


@dataclass(frozen=True)
class PackedZip:
    doc_family: str | None
    files: list[Packed]


@dataclass(frozen=True)
class Listed:
    """A file in a ZIP that stays packed."""

    name: str
    size: int
    sha256: str


def write_head(file: BinaryIO, head: Any) -> None:
    text = json.dumps(head).encode()
    write_length(file, len(text))
    file.write(text)


def read_head(file: BinaryIO) -> dict[str, Any]:
    try:
        head = json.loads(read_exactly(file, read_length(file, MAX_HEAD)))
    except ValueError as error:
        raise BrokenMessage("not JSON") from error
    if not isinstance(head, dict):
        raise BrokenMessage("not an object")
    return head


def write_length(file: BinaryIO, length: int) -> None:
    file.write(_LENGTH.pack(length))


def read_length(file: BinaryIO, most: int) -> int:
    [length] = _LENGTH.unpack(read_exactly(file, _LENGTH.size))
    if length > most:
        raise BrokenMessage("too long")
    return int(length)


def read_exactly(file: BinaryIO, size: int) -> bytes:
    data = file.read(size)
    if len(data) != size:
        raise BrokenMessage("cut off")
    return data


def copy_exactly(source: BinaryIO, target: Path, size: int) -> None:
    with target.open("xb") as file:
        while size:
            block = read_exactly(source, min(size, BLOCK))
            file.write(block)
            size -= len(block)
