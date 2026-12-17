"""`/intake <reference>`: e-GP files that the owner downloaded, sent to the bot (§3.1.1, FR-080).

Telegram gives each file as a message of its own, also when several are sent together, so each one
goes to the manual intake as it arrives: it adds to the same tender, and a file that is already there
is not stored again. Only the reference is remembered between them, in memory.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from django.utils import timezone

from common.storage import StorageError, object_store_from_settings
from tenderscout.portals.egp.manual import Intake as Given
from tenderscout.portals.egp.manual import IntakeFile, IntakeRefused, one_line, take_in
from tenderscout.telegram.api import TelegramApi, TelegramError
from tenderscout.telegram.messages import Message, say

SUPPLIER = "OWNER"  # a role, never a name
KEPT = timedelta(minutes=30)  # after the last file
MAX_BYTES = 20 * 1024 * 1024  # a bot can fetch no larger file from Telegram
USAGE = (
    "/intake <reference> id:<e-GP Tender ID>\n"
    "Then send the files you downloaded from e-GP, as files. The Tender ID may be left out. "
    "Or send the files with that line as their caption. /intake done when you have finished."
)
_ID = re.compile(r"(?:^|\s)id:\s*(\S+)", re.IGNORECASE)


@dataclass(frozen=True)
class _Tender:
    reference: str
    egp_id: str | None
    until: datetime


class FileIntake:
    def __init__(self, api: TelegramApi) -> None:
        self._api = api
        self._tender: _Tender | None = None

    def command(self, arguments: str) -> list[Message]:
        if arguments.lower() == "done":
            self._tender = None
            return say("Done. The files go through the normal pipeline.")
        if not self._start(arguments):
            return say(USAGE)
        return say(f"Send the files of {one_line(arguments)[:200]} now, as files.")

    def file(self, document: dict[str, Any], caption: str) -> list[Message]:
        """One file. `caption`: what follows `/intake` in the text sent with it, if anything."""
        if caption:
            self._start(caption)
        tender = self._tender
        if tender is None or tender.until <= timezone.now():
            self._tender = None
            return say(f"Which tender is this file of? Nothing was stored.\n{USAGE}")
        name = one_line(str(document.get("file_name") or "document"))[:200]
        if int(document.get("file_size") or 0) > MAX_BYTES:
            return say(
                f"{name} is larger than 20 MB, which Telegram gives to no bot. Put it in the "
                "upload folder (manage.py egp_intake)."
            )
        self._tender = replace(tender, until=timezone.now() + KEPT)
        return say(f"{name}: {self._take_in(tender, name, str(document['file_id']))}")

    def _start(self, arguments: str) -> bool:
        """Remember the tender of these arguments, if they have a reference."""
        found = _ID.search(arguments)
        reference = _ID.sub(" ", arguments).strip()
        if not reference:
            return False
        until = timezone.now() + KEPT
        self._tender = _Tender(reference, found[1] if found else None, until)
        return True

    def _take_in(self, tender: _Tender, name: str, file_id: str) -> str:
        try:
            data = self._api.download(file_id)
        except TelegramError:
            return "not taken, Telegram did not give it. Send it again."
        given = Given(
            tender_ref=tender.reference,
            supplied_by=SUPPLIER,
            files=[IntakeFile(name, data)],
            egp_tender_id=tender.egp_id,
        )
        try:
            result = take_in(given, object_store_from_settings())
        except IntakeRefused as refused:
            return f"not taken, {refused}"
        except StorageError:
            return (
                "not taken, the document storage does not answer. Send it again later."
            )
        if not result.stored:
            return f"already there, tender {result.tender_id}."
        new = "a new tender, " if result.created else ""
        return f"stored for {new}tender {result.tender_id}. /tender {result.tender_id}"
