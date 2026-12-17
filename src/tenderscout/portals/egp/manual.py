"""e-GP manual intake (§3.1.1): the fallback for when the e-GP adapter is off.

    take_in(Intake(tender_ref="...", supplied_by="bid-manager", files=[...]), store)

A person downloads a tender's files in their own browser and gives them here with the tender
reference: through the upload folder (`inbox`) or the Telegram command (FR-043). Nothing here opens
e-GP. The files are untrusted: they are counted, measured, hashed and stored, never opened or
unpacked. That is the document processor's work (FR-019), as for any other document.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from django.db import transaction
from django.db.models import F, Func, TextField, Value
from django.db.models.functions import Upper
from django.utils import timezone

from common.storage import ObjectStore, sha256_hex
from tenderscout import audit
from tenderscout.classify.decisions import choose
from tenderscout.db.models import Document, Tender, TenderSource
from tenderscout.documents.handover import send_documents
from tenderscout.portals import by_hand
from tenderscout.portals.downloads import extension

MAX_BYTES = 200 * 1024 * 1024  # one intake, as for one archive (§6.3 step 6)
MAX_FILES = 500
MAX_TEXT = 500  # reference, title and file name

# No "@", space, dot or leading digit: not an e-mail address, a full name or a phone number.
_HANDLE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{1,31}")
_TENDER_ID = re.compile(r"[0-9]{1,12}")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


class IntakeRefused(ValueError):
    """Nothing was stored. The message tells the person what to correct."""


@dataclass(frozen=True)
class IntakeFile:
    name: str
    data: bytes


@dataclass(frozen=True)
class Intake:
    tender_ref: str | None
    supplied_by: str  # a role or short handle, never a name or contact details
    files: Sequence[IntakeFile]
    egp_tender_id: str | None = (
        None  # the number in e-GP's list: surer than the reference
    )
    title: str | None = None


@dataclass(frozen=True)
class IntakeResult:
    tender_id: int
    created: bool
    stored: int  # files that are new for this tender
    already_had: int


def check_size(files: int, size: int) -> None:
    """The limits of one intake, also for a caller that has not read the files yet."""
    if files > MAX_FILES:
        raise IntakeRefused(f"at most {MAX_FILES} files can be given at once")
    if size > MAX_BYTES:
        raise IntakeRefused(
            f"the files are larger than {MAX_BYTES // 1024 // 1024} MB together"
        )


def one_line(text: str) -> str:
    """Text from outside, safe to store and print."""
    return _CONTROL.sub("_", text).strip()


def take_in(intake: Intake, store: ObjectStore) -> IntakeResult:
    """Record the tender, or find it again, and store its files, each once. All or nothing in
    the database. Then the new files go to the processor, as after a download. Whoever supplied
    them chose the tender, so no classifier is asked (ADR 0037)."""
    reference = _check(intake)
    with transaction.atomic():
        source, tender, created = _source(intake, reference)
        hashes = {sha256_hex(file.data) for file in intake.files}
        by_hand.add_intake(source, intake.supplied_by, sorted(hashes))
        source.save()
        audit.record(
            audit.Action.CRAWL,
            actor=intake.supplied_by,
            entity="tender",
            entity_id=tender.pk,
            tender_id=tender.pk,
            details={
                "portal": by_hand.PORTAL,
                "portal_key": source.portal_key,
                "source": by_hand.SOURCE,
                "new": created,
            },
        )
        choose(tender, actor=intake.supplied_by, reason="files given by hand")
        kept = [_keep(tender, f, intake.supplied_by, store) for f in intake.files]
    send_documents(tender.pk)
    return IntakeResult(tender.pk, created, sum(kept), len(kept) - sum(kept))


def _check(intake: Intake) -> str:
    """The cleaned reference. Raises IntakeRefused for anything that cannot be used."""
    reference = one_line(intake.tender_ref or "")[:MAX_TEXT]
    if not by_hand.normalise_ref(reference):
        raise IntakeRefused(
            "a tender reference is needed: copy the Tender Reference No. from the "
            "e-GP notice"
        )
    if not _HANDLE.fullmatch(intake.supplied_by):
        raise IntakeRefused(
            "supplied_by must be a role or short handle such as bid-manager: 2 to 32 "
            "letters, digits, - or _, and no name, e-mail address or phone number"
        )
    if intake.egp_tender_id and not _TENDER_ID.fullmatch(intake.egp_tender_id):
        raise IntakeRefused("the e-GP Tender ID is a number such as 40448")
    if not intake.files:
        raise IntakeRefused("there are no files: add the notice and the documents")
    check_size(len(intake.files), sum(len(file.data) for file in intake.files))
    for file in intake.files:
        if not file.data:
            raise IntakeRefused(f"{one_line(file.name)} is empty: download it again")
    return reference


def _source(intake: Intake, reference: str) -> tuple[TenderSource, Tender, bool]:
    """The tender's e-GP row (not saved here), the tender, and whether they are new."""
    normalised = by_hand.normalise_ref(reference)
    title = one_line(intake.title or "")[:MAX_TEXT]
    source = _known(intake.egp_tender_id, normalised)
    if source is None:
        tender = Tender.objects.create(
            title=title or f"e-GP tender {reference}",
            tender_ref=reference,
            tender_ref_normalised=normalised,
        )
        key = intake.egp_tender_id or by_hand.reference_key(normalised)
        source = TenderSource(tender=tender, portal=by_hand.PORTAL, portal_key=key)
        return source, tender, True
    tender = Tender.objects.get(tendersource=source)
    if title and source.last_seen_at is None:  # else the portal's own title is there
        tender.title = title
        tender.save(update_fields=["title"])
    if intake.egp_tender_id:
        source.portal_key = intake.egp_tender_id
    return source, tender, False


def _known(tender_id: str | None, normalised: str) -> TenderSource | None:
    """The e-GP row these files belong to. By reference alone only if one tender has it:
    two procuring entities can use the same one."""
    rows = TenderSource.objects.select_for_update().filter(portal=by_hand.PORTAL)
    if tender_id:
        source: TenderSource | None = rows.filter(portal_key=tender_id).first()
        if source is None:
            return by_hand.waiting_for_id(by_hand.PORTAL, normalised)
        known = by_hand.normalise_ref(source.tender.tender_ref or "")
        if known and known != normalised:
            raise IntakeRefused(
                f"e-GP tender {tender_id} is recorded with another reference: check "
                "the reference and the Tender ID"
            )
        return source
    letters = Func(
        Upper(F("tender__tender_ref")),
        Value(r"\W|_"),
        Value(""),
        Value("g"),
        function="regexp_replace",
        output_field=TextField(),
    )
    same = TenderSource.objects.alias(letters=letters).filter(letters=normalised)
    found = list(rows.filter(pk__in=same.values("pk"))[:2])
    if len(found) > 1:
        raise IntakeRefused(
            "more than one e-GP tender has this reference: give the Tender ID as well"
        )
    return found[0] if found else None


def _keep(tender: Tender, file: IntakeFile, actor: str, store: ObjectStore) -> bool:
    """Store one file. False when the tender already has the same bytes."""
    sha256 = sha256_hex(file.data)
    if Document.objects.filter(tender=tender, sha256=sha256).exists():
        return False
    name = one_line(PurePosixPath(file.name.replace("\\", "/")).name)[:MAX_TEXT]
    year = timezone.localtime().year
    stored = store.put_document(
        by_hand.PORTAL, year, tender.pk, file.data, extension(name)
    )
    document = Document.objects.create(
        tender=tender,
        portal=by_hand.PORTAL,
        title=name,
        storage_key=stored.key,
        sha256=sha256,
    )
    audit.record(
        audit.Action.DOWNLOAD,
        actor=actor,
        entity="document",
        entity_id=document.pk,
        tender_id=tender.pk,
        details={
            "portal": by_hand.PORTAL,
            "source": by_hand.SOURCE,
            "sha256": sha256,
            "name": name,
        },
    )
    return True
