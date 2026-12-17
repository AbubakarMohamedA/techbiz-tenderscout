"""A tender as it is when its pipeline finishes, and how a test reads the e-mails about it."""

from __future__ import annotations

import io
import zipfile
from datetime import UTC, date, datetime
from typing import Any

from django.core import mail
from django.utils import timezone

from common.storage import ObjectStore
from tenderscout.db.models import (
    Notification,
    ProcessingLedger,
    ProcuringEntity,
    TenderSource,
)
from tests.eligibility import scored
from tests.eligibility.asking import answer
from tests.packs.tenders import ppip_file
from tests.portals import ppip_data

REF = "ORPP/OT/02/2026-2027"
FILE_REF = "ORPP_OT_02_2026-2027"
TITLE = "IPPMS upgrade"
CLOSING = datetime(2031, 1, 16, 8, 0, tzinfo=UTC)
CLOSES = "Thu 16 Jan 2031 11:00"


class Finished(scored.Tender):
    """Listed on PPIP, read, with its documents in storage."""

    def __init__(
        self, store: ObjectStore, *mandatory: dict[str, Any], **values: Any
    ) -> None:
        self.store = store
        entity, _ = ProcuringEntity.objects.get_or_create(
            name="Office of the Registrar", name_normalised="OFFICE OF THE REGISTRAR"
        )
        known = {
            "title": TITLE,
            "tender_ref": REF,
            "closing_at": CLOSING,
            "pe": entity,
        }
        super().__init__(*mandatory, **(known | values))
        answer("TAX_COMPLIANCE", valid_until=date(2032, 1, 1))  # past the closing date
        record = ppip_data.tender()
        record.pop("documents")  # so that the register has the files of the test
        TenderSource.objects.create(
            tender=self.row,
            portal="PPIP",
            portal_key=f"{record['ocid']}-{self.id}",
            raw_json=record,
        )
        self.evaluated()

    def document(self, name: str) -> Any:
        if name not in self.documents:
            data = f"%PDF {name}".encode()
            self.documents[name] = self.file(f"{name}.pdf", data)
        return self.documents[name]

    def file(self, name: str, data: bytes, doc_type: str = "TENDER_DOCUMENT") -> Any:
        doc_id = f"{self.id} {name}"
        return ppip_file(self.store, self.row, doc_id, data, name, doc_type)

    def evaluated(self, version: int = 1, *changes: dict[str, Any]) -> None:
        """The read-once ledger after an evaluation; a change is queued as the ledger does."""
        now = timezone.now()
        ProcessingLedger.objects.update_or_create(
            tender=self.row,
            defaults={
                "fingerprint": f"{version:064x}",
                "first_evaluated_at": now,
                "last_evaluated_at": now,
                "evaluations": version,
            },
        )
        if version > 1:
            self.queued("UPDATED", version, *changes)

    def queued(self, template: str, version: int, *changes: dict[str, Any]) -> None:
        Notification.objects.create(
            tender_id=self.id,
            template=template,
            status="PENDING",
            payload={
                "pack_version": version,
                "portal": "PPIP",
                "changes": list(changes),
            },
        )


def sent() -> list[Any]:
    return list(mail.outbox)


def html(message: Any) -> str:
    [(body, kind)] = message.alternatives
    assert kind == "text/html"
    return str(body)


def header(message: Any, name: str) -> str | None:
    value = message.message()[name]
    return None if value is None else str(value)


def attached(message: Any) -> dict[str, bytes]:
    files = {}
    for name, data, _ in message.attachments:
        files[name] = data.encode() if isinstance(data, str) else data
    return files


def unzipped(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.testzip() is None
        return {name: archive.read(name) for name in archive.namelist()}


def rows(template: str = "TENDER_EMAIL") -> list[Notification]:
    return list(Notification.objects.filter(template=template).order_by("id"))
