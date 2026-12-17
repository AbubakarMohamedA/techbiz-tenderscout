"""Sends tonight's board, once (§14.7, §14.4): by e-mail with the workbook and the calendar, and in the
owner's main chat, where it is pinned in place of the last one."""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable
from functools import partial
from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

from common import storage_keys
from common.logging import log_event
from common.storage import ObjectStore, StorageError, object_store_from_settings
from tenderscout.board import calendar, workbook
from tenderscout.board.calendar import calendar_file
from tenderscout.board.last import EMAIL, pinned_before
from tenderscout.board.last import TELEGRAM as TELEGRAM_BOARD
from tenderscout.board.read import Board, read_board
from tenderscout.board.ready import is_past_cutoff, portals_are_read
from tenderscout.board.text import (
    CALLS,
    nothing_to_build,
    short_text,
    title,
    whole_text,
)
from tenderscout.board.workbook import board_workbook
from tenderscout.classify.possible import HEADING
from tenderscout.db.models import Notification
from tenderscout.notify.delivery import (
    CHANNEL,
    FAILURES,
    OWNER,
    TELEGRAM,
    Key,
    Send,
    Sent,
    Tally,
    alert,
    deliver,
    is_over,
    send_parts,
)
from tenderscout.notify.message import TEMPLATES, message, message_id
from tenderscout.notify.parts import Attachment
from tenderscout.notify.receivers import board_receivers
from tenderscout.notify.subject import PREFIX
from tenderscout.packs.page import template
from tenderscout.telegram.api import TelegramApi, TelegramError

logger = logging.getLogger("tenderscout.board")


def send_board(
    store: ObjectStore | None = None, api: TelegramApi | None = None
) -> dict[str, Sent] | None:
    """Call it every few minutes. Returns what came of each channel, or None when there is nothing
    to send: it is too early, or everybody has tonight's board."""
    now = timezone.now()
    night = timezone.localdate(now)
    todo = {
        channel: waiting
        for channel, keys in _keys(night).items()
        if (waiting := [key for key in keys if not is_over(key)])
    }
    if not todo:
        return None
    due = is_past_cutoff(now) or _has_begun(night)
    if not due and not portals_are_read(night):
        return None
    try:
        board = read_board()
        if board.waits and not due:
            return None
        files = _files(board)
    except Exception as error:
        _could_not(night, "it", error, CHANNEL)
        raise
    _keep(night, files, store)
    senders: dict[str, Callable[[list[Key], Tally], None]] = {
        CHANNEL: partial(_email, board, files),
        TELEGRAM: partial(_post, board, files, api),
    }
    return {
        channel: _send(night, channel, keys, senders[channel])
        for channel, keys in todo.items()
    }


def board_email(board: Board, files: list[Attachment]) -> EmailMultiAlternatives:
    made = message(
        f"{PREFIX} {title(board)}",
        "board.html",
        whole_text(board),
        {"Message-ID": message_id(f"board.{board.night}", board.night.toordinal())},
        b=board,
        title=title(board),
        row_page=template("board_row.html", TEMPLATES),
        calls_heading=CALLS,
        possible_heading=HEADING,
        nothing_to_build=nothing_to_build(board) if board.nothing_to_build else "",
    )
    for file in files:
        made.attach(file.name, file.data, file.mime)
    return made


def _keys(night: dt.date) -> dict[str, list[Key]]:
    """Who gets the board, for each channel that is on."""
    config = settings.TENDERSCOUT_ENV.notify
    keys = {}
    if CHANNEL in config.channels:
        keys[CHANNEL] = [
            Key.of_night(night, EMAIL, address, CHANNEL)
            for address in board_receivers()
        ]
    if TELEGRAM in config.channels and config.telegram.owner_user_id is not None:
        keys[TELEGRAM] = [Key.of_night(night, TELEGRAM_BOARD, OWNER, TELEGRAM)]
    return keys


def _has_begun(night: dt.date) -> bool:
    """Somebody has it already: the others do not wait for tenders that came since."""
    rows = Notification.objects.filter(template__in=[EMAIL, TELEGRAM_BOARD])
    return rows.filter(payload__night=night.isoformat()).exists()


def _files(board: Board) -> list[Attachment]:
    name = f"Deadline_Board_{board.night}.xlsx"
    return [
        Attachment(name, board_workbook(board), workbook.MIME),
        Attachment(calendar.NAME, calendar_file(board), calendar.MIME),
    ]


def _keep(night: dt.date, files: list[Attachment], store: ObjectStore | None) -> None:
    """In object storage (§7). The team gets its board also when storage is down."""
    keys = (
        storage_keys.deadline_board_xlsx(night),
        storage_keys.deadline_board_ics(night),
    )
    try:
        store = store or object_store_from_settings()
        for key, file in zip(keys, files, strict=True):
            store.put(key, file.data, file.mime)
    except StorageError as error:
        log_event(logger, "board.not_stored", level=logging.WARNING, exc=error)


def _send(
    night: dt.date,
    channel: str,
    keys: list[Key],
    send: Callable[[list[Key], Tally], None],
) -> Sent:
    """One channel that breaks does not stop the other."""
    tally = Tally(channel)
    try:
        send(keys, tally)
    except Exception as error:
        log_event(logger, "board.failed", level=logging.ERROR, exc=error)
        what = "the e-mail" if channel == CHANNEL else "the post on Telegram"
        _could_not(night, what, error, channel)
        return Sent.AGAIN
    tally.tell_owner()
    return tally.result


def _facts(board: Board) -> dict[str, Any]:
    """What the next board compares itself with."""
    rows = (*board.open, *board.submitted)
    closings = {
        str(row.tender_id): timezone.localtime(row.closing).isoformat()
        if row.closing
        else None
        for row in rows
    }
    return {"as_of": board.made_at.isoformat(), "closings": closings}


def _email(
    board: Board, files: list[Attachment], keys: list[Key], tally: Tally
) -> None:
    made = board_email(board, files)
    for key in keys:
        deliver(key, [made], tally, **_facts(board))


def _post(
    board: Board,
    files: list[Attachment],
    api: TelegramApi | None,
    keys: list[Key],
    tally: Tally,
) -> None:
    config = settings.TENDERSCOUT_ENV.notify.telegram
    api, chat = api or TelegramApi(config.bot_token), config.owner_user_id
    if chat is None:  # `_keys` asks for nothing then
        return
    text = short_text(board)
    sends: list[Send] = [lambda _: str(api.send(chat, text))]
    sends += [partial(_upload, api, chat, file) for file in files]
    sends.append(partial(_pin, api, chat, pinned_before(board.night)))
    plan = [["board"], *([file.name] for file in files), ["pin"]]
    for key in keys:
        send_parts(key, sends, tally, plan=plan, **_facts(board))


def _upload(api: TelegramApi, chat: int, file: Attachment, first: str | None) -> str:
    reply_to = int(first) if first else None
    return str(api.send_file(chat, file.name, file.data, reply_to))


def _pin(api: TelegramApi, chat: int, old: int | None, first: str | None) -> str:
    """In place of the old one, which the owner may have unpinned or deleted."""
    try:
        api.pin(chat, int(first or 0))
    except TelegramError as error:
        # Pinning again does no harm, so it is never "may have arrived, do not repeat".
        raise TelegramError(error.status) from None
    if old is not None:
        try:
            api.unpin(chat, old)
        except TelegramError as error:
            log_event(logger, "board.not_unpinned", status=error.status)
    return str(first)


def _could_not(night: dt.date, what: str, error: Exception, channel: str) -> None:
    """Tell the owner once a night. The kind of error only: its words may quote a document."""
    text = f"Deadline Board: {what} could not be made ({type(error).__name__})."
    marks = {"night": night.isoformat()}
    told = Notification.objects.filter(
        template=FAILURES[channel], payload__contains={"text": text} | marks
    )
    if not told.exists():
        alert(None, text, channel, **marks)
