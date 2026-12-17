"""Bundles are made with an in-process S3 and, except in one test, without LibreOffice."""

from __future__ import annotations

from pathlib import Path

import pytest
from types_boto3_s3 import S3Client

from common.storage import ObjectStore
from tests.storage.conftest import s3, storage_config

__all__ = ["s3"]
MADE_PDF = b"%PDF-1.7 made from the captured notice"


@pytest.fixture
def store(s3: S3Client) -> ObjectStore:
    return ObjectStore(storage_config())


@pytest.fixture
def notice_html(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Stands in for LibreOffice; holds the pages it was given."""
    given: list[str] = []

    def convert(source: Path, to: str, workdir: Path) -> Path:
        given.append(source.read_text(encoding="utf-8"))
        made = workdir / f"made.{to}"
        made.write_bytes(MADE_PDF)
        return made

    monkeypatch.setattr("tenderscout.packs.notice.convert", convert)
    return given
