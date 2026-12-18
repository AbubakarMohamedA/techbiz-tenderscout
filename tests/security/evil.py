"""Harmless stand-ins for malicious files: what they try to do is visible, and does no damage."""

from __future__ import annotations

import io
import stat
import zipfile
from pathlib import Path

import pymupdf

_MB = 1024 * 1024


def pdf_with_actions(target: Path) -> bytes:
    """Asks its reader to run JavaScript and then a program that makes `target`, and carries a
    script."""
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Invitation to tender for a records system, number 7.")
    launch = f"<</S/Launch/F(/usr/bin/touch)/Unix({target})>>"
    script = (
        f"<</S/JavaScript/JS(app.launchURL\\('file://{target}'\\);)/Next {launch}>>"
    )
    pdf.xref_set_key(pdf.pdf_catalog(), "OpenAction", script)
    pdf.embfile_add("run.sh", f"touch {target}".encode())
    return bytes(pdf.tobytes())


def make_zip(*members: tuple[str, bytes], link: bool = False) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as out:
        for name, content in members:
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = ((stat.S_IFLNK if link else 0) | 0o644) << 16
            out.writestr(info, content)
    return data.getvalue()


def evil_zips(max_files: int) -> dict[str, bytes]:
    return {
        "path outside": make_zip(("../../etc/cron.d/evil", b"x")),
        "absolute path": make_zip(("/etc/cron.d/evil", b"x")),
        "symbolic link": make_zip(("link", b"/etc/passwd"), link=True),
        "bomb": make_zip(*((f"{n}.txt", bytes(60 * _MB)) for n in range(4))),
        "too many files": make_zip(*((f"{n}", b"") for n in range(max_files + 1))),
    }
