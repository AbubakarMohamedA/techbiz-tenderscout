"""Safe unpacking of ZIP files (§6.3 step 6, ADR 0014).

Files are written as 0001, 0002, ... with mode 0600 into the folder the caller gives, so a name in
the archive never becomes a path, a command or a Python module. An archive that breaks a rule is
refused whole and leaves nothing behind. Archives inside the archive are not opened.
"""

from __future__ import annotations

import lzma
import os
import re
import stat
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

from tenderscout.documents.errors import ArchiveRefused

MAX_FILES = 500
MAX_BYTES = 200 * 1024 * 1024  # unpacked, all files together
_BLOCK = 1024 * 1024
_ENCRYPTED = 0x1
_DAMAGED = (
    zipfile.BadZipFile,
    zlib.error,
    lzma.LZMAError,
    EOFError,
    ValueError,
    NotImplementedError,  # a compression method Python does not know
)


@dataclass(frozen=True)
class Member:
    name: str  # the path inside the archive, as written there: for display only
    path: Path
    size: int


def unpack(archive: Path, folder: Path) -> list[Member]:
    """Every file of `archive`, in its order, written into the empty folder `folder`."""
    written: list[Member] = []
    try:
        with zipfile.ZipFile(archive) as source:
            files = [info for info in source.infolist() if not info.is_dir()]
            _check(files)
            room = MAX_BYTES
            for number, info in enumerate(files, start=1):
                target = folder / f"{number:04d}"
                written.append(Member(info.filename, target, 0))
                size = _write(source, info, target, room)
                written[-1] = Member(info.filename, target, size)
                room -= size
    except BaseException as error:
        for member in written:
            member.path.unlink(missing_ok=True)
        if isinstance(error, _DAMAGED):
            raise ArchiveRefused("the archive is damaged or cannot be read") from error
        raise  # refused, or trouble of this machine such as a full disk
    return written


def check_size(archive: Path) -> None:
    """Refuse an Office file (a ZIP too) that would unpack to more than the limit."""
    try:
        with zipfile.ZipFile(archive) as source:
            # Python never unpacks more of a member than the size declared here.
            _check_total(sum(info.file_size for info in source.infolist()))
    except _DAMAGED as error:
        raise ArchiveRefused("the file is damaged or cannot be read") from error


def _check(files: list[zipfile.ZipInfo]) -> None:
    if len(files) > MAX_FILES:
        raise ArchiveRefused(f"{len(files)} files, more than {MAX_FILES}")
    _check_total(sum(info.file_size for info in files))
    for info in files:
        if _leads_outside(info.filename):
            raise ArchiveRefused("a file name leads outside the archive's folder")
        if stat.S_ISLNK(info.external_attr >> 16):
            raise ArchiveRefused("the archive holds a symbolic link")
        if info.flag_bits & _ENCRYPTED:
            raise ArchiveRefused("the archive needs a password")


def _check_total(size: int) -> None:
    if size > MAX_BYTES:
        raise ArchiveRefused(f"larger than {MAX_BYTES} bytes when unpacked")


def _leads_outside(name: str) -> bool:
    """Absolute, with a drive letter, or with a `..` part; `\\` separates on Windows."""
    parts = re.split(r"[/\\]", name)
    return not parts[0] or ".." in parts or bool(re.match(r"[A-Za-z]:", name))


def _write(
    source: zipfile.ZipFile, info: zipfile.ZipInfo, target: Path, room: int
) -> int:
    """Count the real bytes too: the sizes in the archive are the sender's claim."""
    size = 0
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    with source.open(info) as data, os.fdopen(os.open(target, flags, 0o600), "wb") as f:
        while block := data.read(_BLOCK):
            size += len(block)
            if size > room:
                raise ArchiveRefused(f"larger than {MAX_BYTES} bytes when unpacked")
            f.write(block)
    return size
