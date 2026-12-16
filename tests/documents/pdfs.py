"""Small PDFs made for a test: text pages, scanned pages (a picture of text) and stamped scans."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pymupdf

SCANNED = (
    "MANDATORY REQUIREMENTS",
    "Tenderers must attach a valid tax compliance certificate",
    "and a copy of the current business permit",
)


def _write(page: Any, lines: Sequence[str], size: float = 11) -> None:
    for number, line in enumerate(lines):
        page.insert_text((60, 70 + number * size * 1.5), line, fontsize=size)


def text_pdf(path: Path, pages: Sequence[Sequence[str]]) -> Path:
    with pymupdf.open() as pdf:
        for lines in pages:
            _write(pdf.new_page(), lines)
        pdf.save(path)
    return path


def add_scan(pdf: Any, lines: Sequence[str] = SCANNED, stamp: str = "") -> None:
    """A page with only a picture of the lines, and the stamp as real text."""
    with pymupdf.open() as drawn:
        _write(drawn.new_page(), lines, size=14)
        picture = drawn[0].get_pixmap(dpi=200).tobytes("png")
    page = pdf.new_page()
    page.insert_image(page.rect, stream=picture)
    if stamp:
        page.insert_text((60, 800), stamp)


def mixed_pdf(path: Path, *, stamp: str = "") -> Path:
    """Page 1 is text, page 2 a scan."""
    with pymupdf.open() as pdf:
        _write(
            pdf.new_page(),
            ["This page has a text layer of its own, long enough to keep."],
        )
        add_scan(pdf, stamp=stamp)
        pdf.save(path)
    return path
