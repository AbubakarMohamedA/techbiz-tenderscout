"""Archives are unpacked into their own folder, within limits, and nothing in them is run."""

from __future__ import annotations

import stat
import struct
import zipfile
from pathlib import Path

import pytest

from tenderscout.documents import archive
from tenderscout.documents.archive import unpack
from tenderscout.documents.errors import ArchiveRefused

pytestmark = pytest.mark.fr("FR-019")


def _zip(path: Path, files: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
        for name, data in files.items():
            out.writestr(name, data)
    return path


def _zip_one(path: Path, info: zipfile.ZipInfo, data: str) -> Path:
    with zipfile.ZipFile(path, "w") as out:
        out.writestr(info, data)
    return path


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "unpacked"
    path.mkdir()
    return path


def test_files_are_unpacked_with_their_original_path_kept(
    tmp_path: Path, folder: Path
) -> None:
    names = ["Notice.pdf", "Forms/Financial/\tPrice – schedule.xlsx", "a\\b.doc"]
    files = {name: name.encode() for name in names} | {"empty-folder/": b""}
    members = unpack(_zip(tmp_path / "pack.zip", files), folder)
    assert [m.name for m in members] == names
    for member in members:
        assert member.path.read_bytes() == member.name.encode()
        assert member.size == len(member.name.encode())
        assert member.path.parent == folder


def test_a_zip_bomb_is_refused(
    tmp_path: Path, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(archive, "MAX_BYTES", 1_000_000)
    files = {f"{i}.txt": b"0" * 400_000 for i in range(3)}
    source = _zip(tmp_path / "bomb.zip", files)
    assert source.stat().st_size < 10_000
    with pytest.raises(ArchiveRefused, match="larger than"):
        unpack(source, folder)
    assert list(folder.iterdir()) == []


def test_a_bomb_that_lies_about_its_size_is_refused(
    tmp_path: Path, folder: Path
) -> None:
    source = _zip(tmp_path / "liar.zip", {"a.txt": b"0" * 400_000})
    real, small = struct.pack("<L", 400_000), struct.pack("<L", 10)
    source.write_bytes(source.read_bytes().replace(real, small))
    with pytest.raises(ArchiveRefused):
        unpack(source, folder)
    assert list(folder.iterdir()) == []


def test_the_limits_are_those_of_the_blueprint() -> None:
    assert archive.MAX_BYTES == 200 * 1024 * 1024
    assert archive.MAX_FILES == 500


def test_more_than_500_files_are_refused(tmp_path: Path, folder: Path) -> None:
    allowed = _zip(tmp_path / "500.zip", {f"{i}.txt": b"x" for i in range(500)})
    assert len(unpack(allowed, folder)) == 500
    other = tmp_path / "other"
    other.mkdir()
    source = _zip(tmp_path / "501.zip", {f"{i}.txt": b"x" for i in range(501)})
    with pytest.raises(ArchiveRefused, match="501 files"):
        unpack(source, other)
    assert list(other.iterdir()) == []


@pytest.mark.parametrize(
    "name",
    ["../evil.txt", "a/../../evil.txt", "/etc/evil", "..\\evil.txt", "C:\\evil.txt"],
)
def test_path_traversal_is_refused(tmp_path: Path, folder: Path, name: str) -> None:
    source = _zip(tmp_path / "bad.zip", {"good.txt": b"x", name: b"x"})
    with pytest.raises(ArchiveRefused, match="outside"):
        unpack(source, folder)
    assert list(folder.iterdir()) == []


def test_a_symbolic_link_is_refused(tmp_path: Path, folder: Path) -> None:
    link = zipfile.ZipInfo("link")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    with pytest.raises(ArchiveRefused, match="link"):
        unpack(_zip_one(tmp_path / "link.zip", link, "/etc/passwd"), folder)


def test_a_password_protected_archive_is_refused(tmp_path: Path, folder: Path) -> None:
    source = _zip(tmp_path / "locked.zip", {"a.txt": b"x"})
    data = bytearray(source.read_bytes())
    data[data.index(b"PK\x01\x02") + 8] |= 1  # the "encrypted" flag
    source.write_bytes(data)
    with pytest.raises(ArchiveRefused, match="password"):
        unpack(source, folder)


def test_a_damaged_archive_is_refused(tmp_path: Path, folder: Path) -> None:
    source = _zip(tmp_path / "cut.zip", {"a.txt": b"x" * 1000})
    source.write_bytes(source.read_bytes()[:40])
    with pytest.raises(ArchiveRefused, match="damaged"):
        unpack(source, folder)


def test_unpacked_files_cannot_be_executed(tmp_path: Path, folder: Path) -> None:
    script = zipfile.ZipInfo("run.sh")
    script.create_system = 3
    script.external_attr = (stat.S_IFREG | 0o4777) << 16
    source = _zip_one(tmp_path / "script.zip", script, "#!/bin/sh\n")
    [member] = unpack(source, folder)
    assert stat.S_IMODE(member.path.stat().st_mode) == 0o600
