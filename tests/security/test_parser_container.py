"""Documents are parsed in a container without secrets, network or privileges (§16, ADR 0052)."""

from __future__ import annotations

import re
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from tenderscout.documents.errors import ParserStopped, UnsupportedDocument
from tenderscout.parser import client, isolated
from tenderscout.parser.client import ParserMissing
from tenderscout.parser.server import ParserServer
from tests.security.evil import make_zip

pytestmark = pytest.mark.fr("FR-048")

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ROOT / "docker/compose.parser.yml"
DOCKERFILE = ROOT / "docker/parser.Dockerfile"
LETTER = ROOT / "tests/fixtures/documents/invitation.docx"


@pytest.fixture(scope="module")
def stack() -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(COMPOSE.read_text())
    return loaded


def test_parser_worker_has_no_access_to_secrets(stack: dict[str, Any]) -> None:
    parser = stack["services"]["parser"]
    # Nothing that could carry a secret: no variables, env files, secrets or configs.
    carriers = {"environment", "env_file", "secrets", "configs", "networks", "extends"}
    assert not carriers & set(parser)
    assert parser["network_mode"] == "none"
    # Its only mount is the folder of the socket: not the repository, /run/secrets or a home.
    assert parser["volumes"] == ["parser-socket:/run/parser"]
    assert stack["volumes"]["parser-socket"] is None
    # And nothing in the image: the code that parses, and its packages.
    build = DOCKERFILE.read_text()
    assert not re.search(r"^(ARG|ENV) .*(KEY|TOKEN|SECRET|PASSWORD|_URL)", build, re.M)
    assert "ADD " not in build
    copied = re.findall(r"^COPY (.+) \S+$", build, re.M)
    assert [line.split() for line in copied] == [
        ["requirements-parser.txt"],
        ["src/tenderscout/__init__.py"],
        ["src/tenderscout/documents"],
        ["src/tenderscout/parser"],
    ]


def test_parser_worker_has_no_privileges_and_has_limits(stack: dict[str, Any]) -> None:
    parser = stack["services"]["parser"]
    assert parser["cap_drop"] == ["ALL"]
    assert not {"cap_add", "privileged", "devices", "ports", "pid", "ipc"} & set(parser)
    assert parser["security_opt"] == ["no-new-privileges:true"]
    assert parser["read_only"] is True
    [scratch] = parser["tmpfs"]
    assert {"nosuid", "nodev"} <= set(scratch.split(":")[1].split(","))
    assert {"mem_limit", "memswap_limit", "pids_limit", "cpus"} <= set(parser)
    [user] = re.findall(r"^USER (\d+)", DOCKERFILE.read_text(), re.M)
    assert int(user) >= 1000


def test_the_scanner_is_not_published(stack: dict[str, Any]) -> None:
    clamav = stack["services"]["clamav"]
    assert not {"ports", "environment", "env_file", "secrets"} & set(clamav)


def test_images_are_pinned_by_digest(stack: dict[str, Any]) -> None:
    images = re.findall(r"^FROM (\S+)", DOCKERFILE.read_text(), re.M)
    images.append(stack["services"]["clamav"]["image"])
    assert len(images) == 2
    assert all(re.search(r"@sha256:[0-9a-f]{64}$", image) for image in images)


def test_the_parser_needs_neither_django_nor_the_settings() -> None:
    code = (
        "import sys; sys.path.insert(0, 'src');"
        "import tenderscout.parser.server, tenderscout.parser.work;"
        "print(*{m.split('.')[0] for m in sys.modules})"
    )
    run = subprocess.run(  # noqa: S603 - fixed program and code
        [sys.executable, "-I", "-c", code],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )  # fmt: skip
    loaded = set(run.stdout.split())
    assert "pymupdf" in loaded
    assert not loaded & {"django", "common", "config", "psycopg", "boto3", "redis"}


def test_the_image_gets_the_worker_s_versions_and_no_client_of_our_services() -> None:
    def pins(name: str) -> dict[str, str]:
        text = (ROOT / name).read_text()
        return dict(re.findall(r"^([A-Za-z0-9_.-]+)==([^\s\\]+)", text, re.M))

    parser, worker = pins("requirements-parser.txt"), pins("requirements.txt")
    assert {"pymupdf", "openpyxl", "ocrmypdf"} <= set(parser)
    assert not set(parser) & {"django", "psycopg", "boto3", "redis", "anthropic"}
    assert parser == {name: worker.get(name) for name in parser}


@pytest.fixture
def parser_socket(tmp_path: Path, safety: Callable[..., None]) -> Iterator[Path]:
    path = tmp_path / "parser.sock"
    with ParserServer(path) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        safety(parser_socket=str(path))
        yield path
        server.shutdown()


@pytest.mark.usefixtures("parser_socket")
def test_the_worker_asks_the_parser_over_its_socket() -> None:
    content = client.read(LETTER.read_bytes())
    assert "INVITATION" in content.pages[0].text.upper()
    with pytest.raises(UnsupportedDocument, match="not a PDF"):
        client.read(b"hello")


@pytest.mark.usefixtures("parser_socket")
def test_files_of_a_zip_come_back_over_the_socket(tmp_path: Path) -> None:
    data = make_zip(("a/one.txt", b"first"), ("two.txt", b""))
    folder = tmp_path / "files"
    folder.mkdir()
    pack = client.read_pack(data, folder)
    assert [(f.member.name, f.member.path.read_bytes()) for f in pack.files] == [
        ("a/one.txt", b"first"),
        ("two.txt", b""),
    ]
    listed = client.contents(data)
    assert listed is not None
    assert [(one.name, one.size) for one in listed] == [
        ("a/one.txt", 5),
        ("two.txt", 0),
    ]
    assert client.contents(b"%PDF-1.7") is None


@pytest.mark.usefixtures("parser_socket")
def test_a_crash_in_the_container_ends_one_document_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(isolated, "_BOOT", "raise SystemExit(3)")
        with pytest.raises(ParserStopped):
            client.read(b"%PDF-1.7")
    assert client.read(LETTER.read_bytes()).pages


def test_the_server_refuses_a_request_that_is_too_large(
    parser_socket: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tenderscout.parser.server.MAX_REQUEST", 100)
    with pytest.raises(ParserStopped):
        client.read(b"%PDF-1.7" + bytes(1000))


def test_without_the_parser_the_servers_wait(
    tmp_path: Path, safety: Callable[..., None]
) -> None:
    safety("production", parser_socket=str(tmp_path / "nobody.sock"))
    with pytest.raises(ParserMissing):
        client.read(b"%PDF-1.7")
