"""Object keys of the storage layout in blueprint §7.

The layout's root folder `tenderscout/` is the bucket (S3_BUCKET), so keys start at docs/,
notices/ and so on (ADR 0008). Every part is checked, and free text such as a tender reference
(`AFA/732/RFQ/0078/2026-27`) becomes one safe file-name part: it can never add a folder.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime

PORTALS = ("egp", "ppip")  # tenderscout.db.choices.PORTALS, lower-case in keys
PORTFOLIO_EXTS = ("png", "jpg", "pdf")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_EXT = re.compile(r"[a-z0-9]{1,10}")
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_FINANCIAL_YEAR = re.compile(r"\d{4}-\d{2}")
MIN_YEAR, MAX_YEAR = 2000, 2100


def _portal(portal: str) -> str:
    value = portal.lower()
    if value not in PORTALS:
        raise ValueError(f"portal must be one of {PORTALS}, not {portal!r}")
    return value


def _positive(name: str, value: int) -> int:
    if value < 1:
        raise ValueError(f"{name} must be a positive number")
    return value


def _sha256(value: str) -> str:
    if not _SHA256.fullmatch(value):
        raise ValueError("sha256 must be 64 lower-case hex characters")
    return value


def _ext(ext: str) -> str:
    value = ext.lower().removeprefix(".")
    if not _EXT.fullmatch(value):
        raise ValueError(f"ext must be 1-10 letters or digits, not {ext!r}")
    return value


def safe_part(name: str, text: str) -> str:
    """Free text as one file-name part: runs of other characters become `_`."""
    value = _UNSAFE.sub("_", text).strip("._")
    if not value:
        raise ValueError(f"{name} has no usable characters: {text!r}")
    return value


def document(portal: str, year: int, tender_id: int, sha256: str, ext: str) -> str:
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise ValueError(f"year must be between {MIN_YEAR} and {MAX_YEAR}")
    return (
        f"docs/{_portal(portal)}/{year}/{_positive('tender_id', tender_id)}/"
        f"{_sha256(sha256)}.{_ext(ext)}"
    )


def notice(portal: str, tender_id: int, taken_at: datetime) -> str:
    if taken_at.tzinfo is None:
        raise ValueError("taken_at needs a timezone")
    stamp = taken_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"notices/{_portal(portal)}/{_positive('tender_id', tender_id)}/{stamp}.pdf"


def portfolio(repo: str, sha256: str, ext: str) -> str:
    value = _ext(ext)
    if value not in PORTFOLIO_EXTS:
        raise ValueError(f"ext must be one of {PORTFOLIO_EXTS}, not {ext!r}")
    return f"portfolio/{safe_part('repo', repo)}/{_sha256(sha256)}.{value}"


def _versioned(folder: str, tender_id: int, version: int) -> str:
    return (
        f"{folder}/{_positive('tender_id', tender_id)}/v{_positive('version', version)}"
    )


def pack(tender_id: int, version: int, ref: str) -> str:
    folder = _versioned("packs", tender_id, version)
    return f"{folder}/TechBiz_Bid_Draft_{safe_part('ref', ref)}.docx"


def portal_documents_zip(tender_id: int, version: int, ref: str) -> str:
    folder = _versioned("bundles", tender_id, version)
    return f"{folder}/{safe_part('ref', ref)}_Portal_Documents.zip"


def tender_bundle_zip(tender_id: int, version: int, ref: str) -> str:
    folder = _versioned("bundles", tender_id, version)
    return f"{folder}/{safe_part('ref', ref)}_TenderBundle.zip"


def requirements_xlsx(tender_id: int, version: int, ref: str) -> str:
    """Next to the bundle it is also a part of: §7 names no place for it (ADR 0029)."""
    folder = _versioned("bundles", tender_id, version)
    return f"{folder}/requirements_{safe_part('ref', ref)}.xlsx"


def clarification_letter(tender_id: int, ref: str) -> str:
    return (
        f"letters/{_positive('tender_id', tender_id)}/"
        f"Clarification_Request_{safe_part('ref', ref)}.docx"
    )


def deadline_board_xlsx(day: date) -> str:
    return f"boards/{day.isoformat()}/Deadline_Board_{day.isoformat()}.xlsx"


def deadline_board_ics(day: date) -> str:
    return f"boards/{day.isoformat()}/TenderScout_Deadlines.ics"


def run_file(run_id: int, name: str) -> str:
    if not _NAME.fullmatch(name) or ".." in name:
        raise ValueError(f"name must be a plain file name, not {name!r}")
    return f"runs/{_positive('run_id', run_id)}/{name}"


def ocds(financial_year: str, gzipped: bool = False) -> str:
    if not _FINANCIAL_YEAR.fullmatch(financial_year):
        raise ValueError(
            f"financial_year must look like 2025-26, not {financial_year!r}"
        )
    return f"ocds/{financial_year}.json{'.gz' if gzipped else ''}"
