"""The upload folder of e-GP manual intake (§3.1.1): one folder per tender, holding the files and an
intake.txt with the tender reference and who supplied them. What happened is written back."""

from __future__ import annotations

from pathlib import Path

import pytest
from django.core.management import CommandError, call_command
from types_boto3_s3 import S3Client

from common.storage import ObjectStore, StorageError
from tenderscout.db.models import Document, Tender, TenderSource
from tenderscout.portals.by_hand import manual_mark
from tenderscout.portals.egp import inbox
from tests.storage.conftest import storage_config

pytestmark = [pytest.mark.fr("FR-080"), pytest.mark.django_db]

COMMAND_STORE = (
    "tenderscout.db.management.commands.egp_intake.object_store_from_settings"
)
FORM = "reference: NIRA/913/0463/2026-27\nsupplied_by: bid-manager\n"


@pytest.fixture
def store(s3: S3Client) -> ObjectStore:
    return ObjectStore(storage_config())


def upload(inbox_folder: Path, name: str, form: str | None = FORM) -> Path:
    folder = inbox_folder / name
    folder.mkdir()
    if form is not None:
        (folder / "intake.txt").write_text(form, encoding="utf-8")
    (folder / "notice.pdf").write_bytes(b"%PDF notice")
    return folder


def outcome(tmp_path: Path, where: str) -> str:
    """The note beside the moved folder."""
    (note,) = (tmp_path / where).glob("*.txt")
    assert note.with_suffix("").is_dir()
    return note.read_text(encoding="utf-8")


def test_a_folder_with_a_reference_becomes_a_tender(
    store: ObjectStore, tmp_path: Path
) -> None:
    form = FORM + "egp_tender_id: 41495\ntitle: Lining of a canal\n"
    upload(tmp_path, "canal", form)

    report = inbox.take_in_folder(tmp_path, store)

    assert (report.taken, report.refused) == (1, 0)
    tender = Tender.objects.get()
    assert tender.title == "Lining of a canal"
    assert TenderSource.objects.get().portal_key == "41495"
    assert [d.title for d in Document.objects.all()] == ["notice.pdf"]  # not the form
    mark = manual_mark(tender.pk)
    assert mark is not None
    assert mark.supplied_by == ("bid-manager",)
    assert not (tmp_path / "canal").exists()
    assert f"tender {tender.pk}" in outcome(tmp_path, "done")


@pytest.mark.parametrize(
    ("form", "says"),
    [
        (None, "tender reference"),
        ("supplied_by: bid-manager\n", "tender reference"),
        ("reference: A/1/2026\n", "role or short handle"),
        ("just text", "intake.txt"),
        (FORM + FORM, "at most once"),
        (FORM + "refrence: typo\n", "refrence"),
        (FORM + "egp_tender_id: abc\n", "Tender ID"),
    ],
)
def test_a_folder_that_cannot_be_used_is_refused_with_the_reason(
    store: ObjectStore, tmp_path: Path, form: str | None, says: str
) -> None:
    upload(tmp_path, "x", form)
    report = inbox.take_in_folder(tmp_path, store)
    assert (report.taken, report.refused) == (0, 1)
    assert says in outcome(tmp_path, "refused")
    assert Tender.objects.count() == 0


def test_the_form_as_windows_notepad_saves_it(
    store: ObjectStore, tmp_path: Path
) -> None:
    folder = upload(tmp_path, "x", None)
    form = (
        "\ufeffReference: 0463\r\nsupplied_by: owner\r\n\r\ntitle: Phase 2: canal\r\n"
    )
    (folder / "intake.txt").write_bytes(form.encode("utf-8"))
    assert inbox.take_in_folder(tmp_path, store).taken == 1
    tender = Tender.objects.get()
    assert (tender.tender_ref, tender.title) == ("0463", "Phase 2: canal")


@pytest.mark.parametrize("form", [b"\xff\xfe\x00", b"x" * 10_001])
def test_a_form_that_is_no_short_text_is_refused(
    store: ObjectStore, tmp_path: Path, form: bytes
) -> None:
    (upload(tmp_path, "x", None) / "intake.txt").write_bytes(form)
    assert inbox.take_in_folder(tmp_path, store).refused == 1


def test_one_refused_folder_does_not_stop_the_others(
    store: ObjectStore, tmp_path: Path
) -> None:
    upload(tmp_path, "a", None)
    upload(tmp_path, "b")
    report = inbox.take_in_folder(tmp_path, store)
    assert (report.taken, report.refused) == (1, 1)
    again = inbox.take_in_folder(tmp_path, store)  # done/ and refused/ are left alone
    assert (again.taken, again.refused) == (0, 0)


def test_links_and_folders_are_refused_and_never_followed(
    store: ObjectStore, tmp_path: Path
) -> None:
    root = tmp_path / "inbox"
    root.mkdir()
    secret = tmp_path / "secret.txt"
    secret.write_text("not for the bot")
    (upload(root, "link") / "tender.pdf").symlink_to(secret)
    (upload(root, "form", None) / "intake.txt").symlink_to(secret)
    (upload(root, "nested") / "more").mkdir()
    (root / "outside").symlink_to(tmp_path)  # a link in place of a folder

    report = inbox.take_in_folder(root, store)

    assert (report.taken, report.refused) == (0, 4)
    assert Document.objects.count() == 0
    reasons = [p.read_text() for p in (root / "refused").glob("*.txt")]
    assert len(reasons) == 3
    assert all("only plain files" in r for r in reasons)
    assert secret.read_text() == "not for the bot"


def test_files_outside_a_folder_are_refused_and_left(
    store: ObjectStore, tmp_path: Path
) -> None:
    (tmp_path / "loose.pdf").write_bytes(b"%PDF")
    report = inbox.take_in_folder(tmp_path, store)
    assert report.refused == 1
    assert "tender reference" in report.lines[0]
    assert (tmp_path / "loose.pdf").exists()


def test_a_large_file_is_refused_without_being_read(
    store: ObjectStore, tmp_path: Path
) -> None:
    with (upload(tmp_path, "big") / "big.zip").open("wb") as file:
        file.truncate(10**12)  # takes no disk space; reading it would use up the memory
    assert inbox.take_in_folder(tmp_path, store).refused == 1
    assert "larger than" in outcome(tmp_path, "refused")


def test_hidden_files_of_the_desktop_are_not_documents(
    store: ObjectStore, tmp_path: Path
) -> None:
    (upload(tmp_path, "mac") / ".DS_Store").write_bytes(b"x")
    inbox.take_in_folder(tmp_path, store)
    assert [d.title for d in Document.objects.all()] == ["notice.pdf"]


def test_a_storage_failure_leaves_the_folder_for_the_next_try(
    store: ObjectStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = upload(tmp_path, "canal")

    def down(*_: object, **__: object) -> None:
        raise StorageError("cannot reach S3_ENDPOINT")

    monkeypatch.setattr(store, "put", down)
    with pytest.raises(StorageError):
        inbox.take_in_folder(tmp_path, store)
    assert folder.exists()
    assert Tender.objects.count() == 0


def test_the_command_reads_the_folder_and_says_what_happened(
    store: ObjectStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(COMMAND_STORE, lambda: store)
    upload(tmp_path, "a", None)
    upload(tmp_path, "b")
    call_command("egp_intake", str(tmp_path))
    out = capsys.readouterr().out
    assert "a: refused" in out
    assert "1 taken in, 1 refused" in out
    with pytest.raises(CommandError, match="no such folder"):
        call_command("egp_intake", str(tmp_path / "missing"))
