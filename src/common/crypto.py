"""Application-level encryption of our private data (§12.3, §16, ADR 0052): AES-256-GCM.

A sealed value is the text `enc:v1:<key id>:<nonce and ciphertext in base64>`. Its purpose (the
table and column) is authenticated with it, so it opens in its own column only. The plain text
is filled up to a multiple of 64 bytes, because its length would tell "true" from "false".

DATA_ENCRYPTION_KEY holds the key; while it is rotated, the new key and below it the old one.
The first seals, all of them open.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import secrets
from collections.abc import Sequence
from functools import lru_cache

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings

PREFIX = "enc:v1:"
_KEY_BYTES = 32
_NONCE_BYTES = 12
_LENGTH_BYTES = 4
_BLOCK = 64
_MIN_DIFFERENT = 8  # random bytes have about 30 different ones: this catches "aaaa..."


class EncryptionError(RuntimeError):
    """Private data cannot be sealed or opened. Never says what the data is."""


class KeyMissing(EncryptionError):
    """DATA_ENCRYPTION_KEY is not set."""


class CannotDecrypt(EncryptionError):
    """Plain text, damaged, of another column, or sealed with a key that is not here."""


def parse_keys(text: str) -> tuple[bytes, ...]:
    """The keys, one per line, in base64 (of either alphabet, with or without padding)."""
    keys = [_parse_key(line) for line in text.split()]
    if not keys:
        raise ValueError("must be 32 random bytes in base64")
    return tuple(dict.fromkeys(keys))


def _parse_key(line: str) -> bytes:
    standard = line.rstrip("=").replace("-", "+").replace("_", "/")
    try:
        key = base64.b64decode(standard + "=" * (-len(standard) % 4), validate=True)
    except binascii.Error:
        key = b""
    if len(key) != _KEY_BYTES or len(set(key)) < _MIN_DIFFERENT:
        raise ValueError("must be 32 random bytes in base64 (one key per line)")
    return key


class Cipher:
    def __init__(self, keys: Sequence[bytes]) -> None:
        self._keys = {_key_id(key): AESGCM(key) for key in keys}
        self._current = _key_id(keys[0])

    def seal(self, plain: str, purpose: str) -> str:
        data = plain.encode()
        data = len(data).to_bytes(_LENGTH_BYTES) + data
        data += bytes(-len(data) % _BLOCK)
        nonce = secrets.token_bytes(_NONCE_BYTES)
        sealed = self._keys[self._current].encrypt(nonce, data, purpose.encode())
        text = base64.b64encode(nonce + sealed).decode()
        return f"{PREFIX}{self._current}:{text}"

    def open(self, sealed: str, purpose: str) -> str:
        key_id, _, text = sealed.removeprefix(PREFIX).partition(":")
        key = self._keys.get(key_id)
        if not sealed.startswith(PREFIX):
            raise CannotDecrypt(f"{purpose} holds a value that is not encrypted")
        if key is None:
            raise CannotDecrypt(f"{purpose}: DATA_ENCRYPTION_KEY lacks the key of it")
        try:
            raw = base64.b64decode(text, validate=True)
            nonce, rest = raw[:_NONCE_BYTES], raw[_NONCE_BYTES:]
            data = key.decrypt(nonce, rest, purpose.encode())
        except (binascii.Error, InvalidTag, ValueError) as error:
            raise CannotDecrypt(f"{purpose} holds a damaged value") from error
        size = int.from_bytes(data[:_LENGTH_BYTES])
        return data[_LENGTH_BYTES : _LENGTH_BYTES + size].decode()

    def is_current(self, sealed: str) -> bool:
        """Sealed with the first key: the others can be thrown away."""
        return sealed.startswith(f"{PREFIX}{self._current}:")


def _key_id(key: bytes) -> str:
    """Says which key, and nothing about it."""
    return hashlib.sha256(b"tenderscout key id" + key).hexdigest()[:8]


def cipher_from_settings() -> Cipher:
    text = settings.TENDERSCOUT_ENV.services.data_encryption_key
    if not text:
        raise KeyMissing(
            "private data needs DATA_ENCRYPTION_KEY_FILE: the README (FR-048) says how to make the key"
        )
    return _cipher(text)


@lru_cache(maxsize=4)
def _cipher(text: str) -> Cipher:
    return Cipher(parse_keys(text))
