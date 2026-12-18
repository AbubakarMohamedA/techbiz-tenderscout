"""The alert about a tender in the owner's main chat: a card with buttons, then the portal's
documents as a ZIP in reply to it (§14.3, §14.4). One topic per tender follows with FR-079."""

from __future__ import annotations

from collections.abc import Iterator
from functools import partial

from django.conf import settings

from common.storage import ObjectStore, object_store_from_settings
from tenderscout.db.models import EligibilityAssessment, ProcessingLedger, Tender
from tenderscout.eligibility import estimate
from tenderscout.notify.delivery import (
    OWNER,
    TELEGRAM,
    Key,
    Send,
    Sent,
    Tally,
    is_settled,
    send_parts,
)
from tenderscout.notify.history import (
    History,
    histories,
    new_files,
    told,
    what_changed,
)
from tenderscout.notify.parts import room, split, zip_of
from tenderscout.notify.subject import about, score_text
from tenderscout.notify.tender_email import is_cancelled, portal_documents
from tenderscout.packs import Bundle, build_bundle
from tenderscout.packs.bundle import pack_version
from tenderscout.packs.names import ref_part
from tenderscout.packs.register import Register
from tenderscout.portals.ledger import CANCELLED_MESSAGE, UPDATED_MESSAGE
from tenderscout.telegram.api import Buttons, TelegramApi
from tenderscout.telegram.card import card, card_buttons
from tenderscout.telegram.messages import File, cut
from tenderscout.triage import in_main_queue

ALERT, CANCELLED = "TENDER_TELEGRAM", "TENDER_CANCELLED_TELEGRAM"
MAX_FILE = 49_000_000  # Telegram takes 50 MB from a bot
NO_DOCUMENTS = "No documents: the portal shows none, or the bot has not got them."


def send_tender_alert(
    tender_id: int, store: ObjectStore | None = None, api: TelegramApi | None = None
) -> Sent:
    """Call when the tender's pipeline has finished, when its read-once ledger reports a
    cancellation, and again after `Sent.AGAIN`. The present version is told once."""
    config = settings.TENDERSCOUT_ENV.notify
    chat = config.telegram.owner_user_id
    if TELEGRAM not in config.channels or chat is None:
        return Sent.OFF
    api = api or TelegramApi(config.telegram.bot_token)
    tender = Tender.objects.select_related("pe").get(pk=tender_id)
    version = pack_version(tender_id)
    tally = Tally(TELEGRAM)
    if is_cancelled(tender_id):
        if told(tender_id, ALERT):
            key = Key.for_owner(tender_id, version, CANCELLED)
            text = (
                f"{CANCELLED_MESSAGE}: {about(tender)}\n"
                "The portal shows this tender as cancelled. The bot stops tracking it."
            )
            send_parts(key, [partial(_post, api, chat, text, ())], tally)
            tally.tell_owner()
        return tally.result
    if not in_main_queue(tender):
        return Sent.DIGEST
    key = Key.for_owner(tender_id, version, ALERT)
    if not is_settled(key):
        _send(tender, key, api, chat, store or object_store_from_settings(), tally)
        tally.tell_owner()
    if tally.sent:
        ProcessingLedger.objects.filter(pk=tender_id).update(
            last_notified_pack_version=version
        )
    return tally.result


def kept_out_line(register: Register) -> list[str]:
    if not register.kept_out:
        return []
    count = len(register.kept_out)
    return [f"⚠ Files kept out by the virus scan: {count} (see the document register)"]


def _send(  # noqa: PLR0913, PLR0917  (one call, right above)
    tender: Tender,
    key: Key,
    api: TelegramApi,
    chat: int,
    store: ObjectStore,
    tally: Tally,
) -> None:
    score = score_text(estimate(tender.pk))  # makes the verdict too
    last = EligibilityAssessment.objects.filter(tender=tender).latest("id")
    verdict = str(last.verdict)
    bundle = build_bundle(tender.pk, store)
    [history] = histories(tender.pk, [OWNER], ALERT)
    lines = []
    if history.version is not None:
        changes = what_changed(tender.pk, history, bundle.register, verdict, score)
        lines = [UPDATED_MESSAGE, "What changed", *(f"- {c}" for c in changes), ""]
    if missing := bundle.register.missing:
        lines.append(
            f"⚠ Files on the portal that the bot does not have: {len(missing)}"
        )
    lines += kept_out_line(bundle.register)
    if not bundle.register.files:
        lines.append(NO_DOCUMENTS)
    text = cut("\n".join([*lines, card(tender)]))
    files = list(_files(tender, bundle, history, store))
    sends: list[Send] = [partial(_post, api, chat, text, card_buttons(tender))]
    sends += [partial(_upload, api, chat, file) for file in files]
    send_parts(
        key,
        sends,
        tally,
        plan=[["card"], *([file.name] for file in files)],
        files=sorted(entry.sha256 for entry in bundle.register.files),
        verdict=verdict,
        score=score,
    )


def _files(
    tender: Tender, bundle: Bundle, history: History, store: ObjectStore
) -> Iterator[File]:
    """The ZIP exactly as it is in the bundle; after an update, a ZIP of the new documents only.
    One that is too large for Telegram is divided into numbered ZIPs (§14.6)."""
    documents = portal_documents(bundle, store)
    ref = ref_part(tender.tender_ref, tender.pk)
    name = f"{ref}_Portal_Documents"
    if history.version is None:
        if not documents:
            return
        data = store.get(str(bundle.row.portal_docs_zip_key))
    else:
        new = {entry.sha256 for entry in new_files(bundle.register, history)}
        entries = zip(bundle.register.files, documents, strict=True)
        documents = [document for entry, document in entries if entry.sha256 in new]
        if not documents:
            return
        name = f"{ref}_New_Documents_v{bundle.row.version}"
        data = zip_of(documents)
    if len(data) <= MAX_FILE:
        yield File(f"{name}.zip", data)
        return
    parts = split([], documents, first=room(MAX_FILE), later=room(MAX_FILE))
    for number, part in enumerate(parts, start=1):
        if part.documents:
            which = f"{number}of{len(parts)}"
            yield File(f"{name}_{which}.zip", zip_of(part.documents))
        yield from (File(piece.name, piece.data) for piece in part.files)


def _post(
    api: TelegramApi, chat: int, text: str, buttons: Buttons, first: str | None
) -> str:
    return str(api.send(chat, text, buttons))


def _upload(api: TelegramApi, chat: int, file: File, first: str | None) -> str:
    return str(api.send_file(chat, file.name, file.data, int(first) if first else None))
