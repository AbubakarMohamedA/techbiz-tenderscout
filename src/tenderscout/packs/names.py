"""File names in a bundle: the portal's own, without the characters that are unsafe (§13.6)."""

from __future__ import annotations

import re
import unicodedata
from pathlib import PurePosixPath

from common.storage_keys import safe_part

# File systems allow 255: the order prefix and a copy's "(1)" need room.
MAX_NAME_BYTES = 200
MAX_EXTENSION = 10
MAX_REF = 80
_UNSAFE = re.compile(r'[<>:"/\\|?*]')  # Windows refuses these; / and \ make folders


def file_name(text: str) -> str:
    """Control and formatting characters go too: they can make a name look like another one."""
    kept = "".join(c for c in text if unicodedata.category(c)[0] != "C")
    name = _UNSAFE.sub("", kept).strip(" .") or "document"
    path = PurePosixPath(name)
    ext = path.suffix if len(path.suffix) <= MAX_EXTENSION else ""
    stem = name.removesuffix(ext).encode()[: MAX_NAME_BYTES - len(ext.encode())]
    return stem.decode(errors="ignore") + ext


def ref_part(ref: str | None, tender_id: int) -> str:
    """The tender's reference as a part of file names and storage keys."""
    try:
        return safe_part("ref", ref or "")[:MAX_REF].strip("._")
    except ValueError:  # none, or no letter or digit that can be used
        return f"Tender-{tender_id}"


def last_part(path: str) -> str:
    """The file's own name, out of its path inside a ZIP."""
    return re.split(r"[/\\]", path)[-1] or path
