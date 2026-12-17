"""The Deadline Board (§14.7; FR-044, ADR 0040): the last e-mail of every night, also posted and pinned in
the owner's Telegram chat, with every open tender, the earliest to close on top.

    send_board()   # from the task `notify.deadline_board`, every five minutes: sends tonight's board
                   # once every tender of the night was told, or at DEADLINE_BOARD_CUTOFF
    read_board()   # the board as it is now, for `/deadlines`; FR-045 and FR-033 read it too
"""

from __future__ import annotations

from tenderscout.board.read import Board, read_board
from tenderscout.board.send import send_board

__all__ = ["Board", "read_board", "send_board"]
