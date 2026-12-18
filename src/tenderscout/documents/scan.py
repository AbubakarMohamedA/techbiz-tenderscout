"""ClamAV looks at every stored file before anything opens it (§16, ADR 0052).

The file goes to ClamAV's daemon over its socket (clamd's INSTREAM command); nothing is started here.
Without a scanner the servers fail closed: no file is read. A developer's machine only warns.
"""

from __future__ import annotations

import logging
import re
import socket
import struct

from django.conf import settings

from common.logging import log_event
from tenderscout.documents.errors import DocumentError, InfectedFile

BLOCK = 1024 * 1024
CONNECT_TIMEOUT_S = 10.0
SCAN_TIMEOUT_S = 300.0
_MAX_REPLY = 4096
_FOUND = re.compile(r"stream: (.+) FOUND")
# clamd's AlertExceedsMax: it gave up at one of its limits, so part of the file was not scanned.
_GAVE_UP = "Heuristics.Limits.Exceeded"
_HOST_PORT = re.compile(r"([^/:]+):(\d{1,5})")

logger = logging.getLogger("tenderscout.documents")


class ScannerMissing(RuntimeError):
    """ClamAV is not set up or does not answer: not the document's fault."""


def check_for_viruses(data: bytes) -> None:
    """Raises InfectedFile, a plain DocumentError when the file cannot be scanned, or ScannerMissing
    on the servers when nothing can scan."""
    env = settings.TENDERSCOUT_ENV
    try:
        reply = _ask(env.safety.clamd_address, data)
    except ScannerMissing:
        if env.deployed:
            raise
        code = "SCANNER_MISSING"
        log_event(logger, "scan.skipped", level=logging.WARNING, code=code)
        return
    if reply == "stream: OK":
        return
    found = _FOUND.fullmatch(reply)
    if found and not found[1].startswith(_GAVE_UP):
        raise InfectedFile(f"the virus scanner found {found[1][:100]}")
    raise DocumentError("the virus scanner could not scan the file")


def _ask(address: str, data: bytes) -> str:
    if not address:
        raise ScannerMissing("scanner missing: TENDERSCOUT_CLAMD_ADDRESS is not set")
    try:
        with _connect(address) as clamd:
            clamd.settimeout(SCAN_TIMEOUT_S)
            try:
                _send(clamd, data)
            except ConnectionError:
                pass  # it stops listening when the file is too large: its reply says so
            reply = _reply(clamd)
    except OSError as error:
        raise ScannerMissing("scanner missing: ClamAV does not answer") from error
    if not reply.endswith(b"\0"):
        raise ScannerMissing("scanner missing: ClamAV broke off its answer")
    return reply[:-1].decode(errors="replace").strip()


def _connect(address: str) -> socket.socket:
    if match := _HOST_PORT.fullmatch(address):
        place = (match[1], int(match[2]))
        return socket.create_connection(place, timeout=CONNECT_TIMEOUT_S)
    clamd = socket.socket(socket.AF_UNIX)
    try:
        clamd.settimeout(CONNECT_TIMEOUT_S)
        clamd.connect(address)
    except OSError:
        clamd.close()
        raise
    return clamd


def _send(clamd: socket.socket, data: bytes) -> None:
    clamd.sendall(b"zINSTREAM\0")
    for start in range(0, len(data), BLOCK):
        block = data[start : start + BLOCK]
        clamd.sendall(struct.pack("!L", len(block)) + block)
    clamd.sendall(struct.pack("!L", 0))


def _reply(clamd: socket.socket) -> bytes:
    reply = b""
    while not reply.endswith(b"\0") and len(reply) < _MAX_REPLY:
        part = clamd.recv(_MAX_REPLY)
        if not part:
            break
        reply += part
    return reply
