"""Object storage in memory, for tests of the document processor."""

from __future__ import annotations

from types import SimpleNamespace

from common.storage import ObjectNotFoundError, sha256_hex
from common.storage_keys import document


class MemoryStore:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def get(self, key: str) -> bytes:
        if key not in self.files:
            raise ObjectNotFoundError(key)
        return self.files[key]

    def put_document(
        self, portal: str, year: int, tender_id: int, data: bytes, ext: str
    ) -> SimpleNamespace:
        key = document(portal, year, tender_id, sha256_hex(data), ext)
        self.files[key] = data
        return SimpleNamespace(key=key)
