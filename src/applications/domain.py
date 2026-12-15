"""
Module name   : applications.domain
Purpose       : Plain Python types of the "My applications" context: no Django, no database.
Description   : Application is one row of the citizen's list as the contract publishes it
                (public reference, service name in the caller's language, status code from
                the reference table, submission time in UTC). KeysetPosition is where a page
                ends; ApplicationPage is one page. SessionContext is the Annex 9 session
                information passed to every procedure call: SessionUserId, CorrelationId and
                BatchRunId (Std Annex 9, p.141; 3D §4.4 item 3).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SVC-01      Requirements : REQ-TBD
Unit tests    : src/applications/tests/test_applications_units.py (UT-150..UT-152)
Hard-coding approval : none
Security notes: S3-SEC-11
Sample execute: SessionContext(user_id="citizen-demo-001", correlation_id="...", language="sw")

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class KeysetPosition:
    submitted_at: datetime  # timezone-aware, UTC
    row_id: int  # database key: only ever inside the opaque cursor


@dataclass(frozen=True)
class Application:
    reference: str  # public ID, e.g. APP-2026-100001
    service_name: str
    status: str  # contract value: received | inReview | approved | rejected
    submitted_at: datetime
    position: KeysetPosition


@dataclass(frozen=True)
class ApplicationPage:
    items: tuple[Application, ...]
    limit: int
    next_cursor: str | None


@dataclass(frozen=True)
class SessionContext:
    user_id: str  # IdP subject of the caller; also the row filter
    correlation_id: str  # request ID
    language: str  # "en" or "sw"
    batch_run_id: str | None = None  # set by batch jobs only
