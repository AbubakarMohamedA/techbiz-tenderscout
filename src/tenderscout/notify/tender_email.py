"""One complete e-mail per tender, the moment its pipeline finishes (§14.5)."""

from __future__ import annotations

import io
import mimetypes
import zipfile
from collections.abc import Iterator, Sequence

from django.core.mail import EmailMultiAlternatives

from common.storage import ObjectStore, object_store_from_settings
from tenderscout.db.models import (
    EligibilityAssessment,
    Notification,
    ProcessingLedger,
    Tender,
    TenderChannelRef,
)
from tenderscout.eligibility import Estimate, estimate, notice_for
from tenderscout.notify.content import Content, read_content
from tenderscout.notify.delivery import (
    CANCELLED,
    TENDER,
    Key,
    Sent,
    Tally,
    deliver,
    is_settled,
)
from tenderscout.notify.history import (
    History,
    histories,
    new_files,
    told,
    what_changed,
)
from tenderscout.notify.message import Thread, message, tender_messages
from tenderscout.notify.parts import Attachment, Document
from tenderscout.notify.receivers import everyone, is_on, receivers
from tenderscout.notify.subject import PREFIX, about, tender_subject
from tenderscout.packs import Bundle, build_bundle
from tenderscout.packs.bundle import pack_version
from tenderscout.packs.names import ref_part
from tenderscout.portals.ledger import CANCELLED_MESSAGE, UPDATED_MESSAGE
from tenderscout.triage import in_main_queue

_NOTICES, _DRAFTS = "02_Portal_Notice", "03_Draft"
_OCTETS = "application/octet-stream"


def send_tender_email(tender_id: int, store: ObjectStore | None = None) -> Sent:
    """Call when the tender's pipeline has finished, when its read-once ledger reports a
    cancellation, and again after `Sent.AGAIN`. Whoever has the present version gets nothing."""
    if not is_on():
        return Sent.OFF
    tender = Tender.objects.select_related("pe").get(pk=tender_id)
    if is_cancelled(tender_id):
        return _send_cancelled(tender)
    if not in_main_queue(tender):
        return Sent.DIGEST
    estimates = estimate(tender_id)  # makes the verdict too
    verdict = EligibilityAssessment.objects.filter(tender=tender).latest("id").verdict
    version = pack_version(tender_id)
    waiting = _waiting(tender_id, version, str(verdict))
    tally = Tally()
    if waiting:
        _send(tender, estimates, waiting, store or object_store_from_settings(), tally)
        tally.tell_owner()
    if tally.sent:
        ProcessingLedger.objects.filter(pk=tender_id).update(
            last_notified_pack_version=version
        )
    return tally.result


def receivers_of(tender_id: int, verdict: str) -> list[str]:
    """Those who receive this verdict, and those who were told of the tender before: they may be
    working on it, so they must hear that the verdict fell."""
    now, before = receivers(verdict), told(tender_id)
    return now + [a for a in everyone() if a.casefold() in before and a not in now]


def _waiting(tender_id: int, version: int, verdict: str) -> list[str]:
    to = receivers_of(tender_id, verdict)
    return [a for a in to if not is_settled(Key.of(tender_id, version, TENDER, a))]


def _send(
    tender: Tender,
    estimates: Sequence[Estimate],
    waiting: list[str],
    store: ObjectStore,
    tally: Tally,
) -> None:
    bundle = build_bundle(tender.pk, store)
    content = read_content(tender, bundle, estimates)
    files = {entry.sha256 for entry in bundle.register.files}
    facts = {"verdict": content.verdict, "score": content.score}
    for history, addresses in histories(tender.pk, waiting).items():
        root = _root(tender.pk)
        kind = "full" if history.version is None else "update"
        thread = Thread(tender, content.version, kind, root)
        messages, plan = _compose(content, bundle, history, thread, estimates, store)
        arrived = tally.sent
        for address in addresses:
            key = Key.of(tender.pk, content.version, TENDER, address)
            deliver(key, messages, tally, plan=plan, files=sorted(files), **facts)
        if root is None and tally.sent > arrived:
            TenderChannelRef.objects.update_or_create(
                tender=tender, defaults={"email_thread_message_id": thread.id(1)}
            )


def _compose(  # noqa: PLR0913, PLR0917  (one call, right above)
    content: Content,
    bundle: Bundle,
    history: History,
    thread: Thread,
    estimates: Sequence[Estimate],
    store: ObjectStore,
) -> tuple[list[EmailMultiAlternatives], list[list[str]]]:
    tender, version = content.tender, content.version
    ref = ref_part(tender.tender_ref, tender.pk)
    subject = tender_subject(tender, content.verdict, estimates)
    documents = portal_documents(bundle, store)
    if history.version is None:
        return tender_messages(
            content=content,
            subject=subject,
            changes=[],
            thread=thread,
            files=list(_files(content, bundle, ref, store)),
            documents=documents,
            archive=f"{ref}_Portal_Documents",
        )
    new = {entry.sha256 for entry in new_files(bundle.register, history)}
    entries = zip(bundle.register.files, documents, strict=True)
    return tender_messages(
        content=content,
        subject=f"{UPDATED_MESSAGE}: {subject}",
        changes=what_changed(
            tender.pk, history, bundle.register, content.verdict, content.score
        ),
        thread=thread,
        files=list(_draft(content, bundle, store)),
        documents=[document for entry, document in entries if entry.sha256 in new],
        archive=f"{ref}_New_Documents_v{version}",
    )


def portal_documents(bundle: Bundle, store: ObjectStore) -> list[Document]:
    """The portal's files as they are in its ZIP: in the order of the register."""
    if not bundle.row.portal_docs_zip_key:
        return []
    data = io.BytesIO(store.get(bundle.row.portal_docs_zip_key))
    with zipfile.ZipFile(data) as archive:
        return [Document(info, archive.read(info)) for info in archive.infolist()]


def _files(
    content: Content, bundle: Bundle, ref: str, store: ObjectStore
) -> Iterator[Attachment]:
    yield from _draft(content, bundle, store)
    if bundle.row.requirements_xlsx_key:
        name = f"requirements_{ref}.xlsx"
        yield _attachment(name, store.get(bundle.row.requirements_xlsx_key))
    notices = [
        (name, data)
        for name, data in _in_bundle(bundle, _NOTICES, store)
        if name.endswith(".pdf")
    ]
    for name, data in notices:  # Notice_PPIP.pdf; one per portal
        own = name if len(notices) > 1 else "Notice.pdf"
        yield _attachment(f"{ref}_{own}", data)


def _draft(
    content: Content, bundle: Bundle, store: ObjectStore
) -> Iterator[Attachment]:
    if notice_for(content.verdict).draft and bundle.row.draft_key:
        for name, data in _in_bundle(bundle, _DRAFTS, store):
            yield _attachment(name, data)


def _in_bundle(
    bundle: Bundle, folder: str, store: ObjectStore
) -> Iterator[tuple[str, bytes]]:
    """The notice and the draft have their names in the full bundle only (ADR 0029)."""
    data = io.BytesIO(store.get(str(bundle.row.bundle_zip_key)))
    with zipfile.ZipFile(data) as archive:
        for path in archive.namelist():
            _, where, name = path.split("/", 2) if path.count("/") > 1 else ("", "", "")
            if where == folder:
                yield name, archive.read(path)


def _attachment(name: str, data: bytes) -> Attachment:
    return Attachment(name, data, mimetypes.guess_type(name)[0] or _OCTETS)


def _root(tender_id: int) -> str | None:
    row = TenderChannelRef.objects.filter(tender_id=tender_id).first()
    return row.email_thread_message_id if row else None


# --- cancelled ----------------------------------------------------------------------------------
def is_cancelled(tender_id: int) -> bool:
    """The last thing the read-once ledger said (ADR 0036)."""
    said = Notification.objects.filter(
        tender_id=tender_id, template__in=[UPDATED_MESSAGE, CANCELLED_MESSAGE]
    )
    last = said.order_by("-id").first()
    return last is not None and last.template == CANCELLED_MESSAGE


def _send_cancelled(tender: Tender) -> Sent:
    """One short reply to everybody who knows of the tender (§8.4)."""
    before, version = told(tender.pk), pack_version(tender.pk)
    thread = Thread(tender, version, "cancelled", _root(tender.pk))
    words = "The portal shows this tender as cancelled. The bot stops tracking it."
    tally = Tally()
    for address in everyone():
        if address.casefold() in before:
            one = message(
                f"{CANCELLED_MESSAGE}: {PREFIX} {about(tender)}",
                "cancelled.html",
                f"{about(tender)}\n\n{words}",
                thread.headers(1),
                tender=tender,
                words=words,
            )
            deliver(Key.of(tender.pk, version, CANCELLED, address), [one], tally)
    tally.tell_owner()
    return tally.result
