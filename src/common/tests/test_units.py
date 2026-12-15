"""
Module name   : common.tests.test_units
Purpose       : Unit tests for middleware helpers, throttling, auth helpers, policy and
                localisation tools (UT-020..UT-034, UT-100..UT-132, UT-181; UT-031 retired).
Description   : Request IDs are UUIDs only; traceparent parsing; the fixed-window counter and
                its headers; the principal built from claims; ScopePolicy and PublicEndpoint
                without HTTP; the PO parser, localisation gate and built catalogue (3D §4.8,
                §4.12; S3-API-15, S3-SEC-12, S3-SEC-16, S3-IAM-03).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SEC-02, SEC-03, LOG-02, L10N-01   Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest src/common/tests/test_units.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
2026-12-13 | R23    | CR-0001   | Review 57 | UT-031 retired with the .mo writer; UT-181 checks the built .mo
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from django.core.cache import cache as django_cache
from django.http import HttpResponse
from django.test import RequestFactory

from check_l10n import CATALOGUES, marked_strings, mo_problems, parse_po, problems_for
from common.auth import FileKeySource, Principal, principal_from
from common.errors import ProblemError
from common.middleware import (
    PreAuthRateLimitMiddleware,
    request_id_from,
    trace_id_from,
)
from common.permissions import PublicEndpoint, ScopePolicy
from common.throttling import DECISION_ATTR, Decision, FixedWindow, remember

UUID = "6f1c9a52-3b0e-4b8e-9a63-2d1f0c7e4b11"


def test_ut020_request_id_only_from_a_uuid() -> None:
    assert request_id_from(UUID.upper()) == UUID
    assert request_id_from("abc") != "abc"
    assert len(request_id_from(None)) == 36


def test_ut021_traceparent() -> None:
    trace = "4bf92f3577b34da6a3ce929d0e0e4736"
    assert trace_id_from(f"00-{trace}-00f067aa0ba902b7-01") == trace
    assert trace_id_from(f"00-{'0' * 32}-00f067aa0ba902b7-01") is None
    assert trace_id_from("garbage") is None


def test_ut130_fixed_window_counts_and_resets() -> None:
    window = FixedWindow()
    first = window.hit("user:a", 2, now=120.0)
    second = window.hit("user:a", 2, now=130.0)
    third = window.hit("user:a", 2, now=150.0)
    assert (first.allowed, second.allowed, third.allowed) == (True, True, False)
    assert third.remaining == 0
    assert third.reset_s == 30
    assert window.hit("user:a", 2, now=181.0).allowed  # next minute


def test_ut132_limit_store_failure_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise ConnectionError("cache down")

    monkeypatch.setattr(django_cache, "add", broken)
    with pytest.raises(ProblemError) as caught:
        FixedWindow().hit("user:a", 2)
    assert caught.value.code == "MAINTENANCE"
    response = PreAuthRateLimitMiddleware(lambda _r: HttpResponse())(
        RequestFactory().get("/api/v1/applications")
    )
    assert response.status_code == 503
    assert response["Content-Type"] == "application/problem+json"


def test_ut131_tightest_decision_is_kept() -> None:
    request = RequestFactory().get("/")
    remember(request, Decision(True, 1000, 999, 10))
    remember(request, Decision(True, 100, 99, 10))
    remember(request, Decision(True, 1000, 998, 10))
    assert getattr(request, DECISION_ATTR).limit == 100


def test_ut100_principal_from_claims() -> None:
    principal = principal_from({"sub": "s1", "scope": "a b", "azp": "portal"})
    assert principal == Principal("s1", "portal", frozenset({"a", "b"}))
    assert principal.is_authenticated and not principal.is_anonymous
    assert principal_from({"sub": "s1", "scope": ["a"]}).scopes == frozenset()


def test_ut101_file_key_source_refuses_unknown_kid(tmp_path: Any) -> None:
    jwks = tmp_path / "jwks.json"
    jwks.write_text('{"keys": []}')
    header = "eyJhbGciOiJFUzI1NiIsImtpZCI6Im5vcGUifQ"
    with pytest.raises(jwt.PyJWTError):
        FileKeySource(str(jwks)).signing_key(f"{header}.e30.sig")


def _req(user: object) -> Any:
    return SimpleNamespace(user=user)


def test_ut120_scope_policy() -> None:
    policy = ScopePolicy()
    view = SimpleNamespace(required_scopes=("applications:read",))
    citizen = Principal("s", None, frozenset({"applications:read"}))
    assert policy.has_permission(_req(citizen), view)  # type: ignore[arg-type]
    assert not policy.has_permission(_req(Principal("s", None, frozenset())), view)  # type: ignore[arg-type]
    assert not policy.has_permission(_req(None), view)  # type: ignore[arg-type]
    assert not policy.has_permission(_req(citizen), SimpleNamespace())  # type: ignore[arg-type]
    assert not policy.has_permission(  # a list instead of a tuple is a mistake too
        _req(citizen),
        SimpleNamespace(required_scopes=["applications:read"]),  # type: ignore[arg-type]
    )


def test_ut121_public_endpoint_needs_a_reason() -> None:
    probe: Any = SimpleNamespace(public_reason="probe")
    assert PublicEndpoint().has_permission(_req(None), probe)
    assert not PublicEndpoint().has_permission(_req(None), SimpleNamespace())  # type: ignore[arg-type]


PO = """msgid ""
msgstr "Content-Type: text/plain; charset=UTF-8\\n"

msgid "Hello"
msgstr "Habari"

#, fuzzy
msgid "Fuzzy one"
msgstr "Si hakika"

msgid "Long "
"text"
msgstr ""
"Maandishi "
"marefu"
"""


def test_ut030_po_parser() -> None:
    entries = {e.msgid: e for e in parse_po(PO)}
    assert entries["Hello"].msgstr == "Habari"
    assert entries["Fuzzy one"].fuzzy
    assert entries["Long text"].msgstr == "Maandishi marefu"


def test_ut032_l10n_gate_finds_every_problem() -> None:
    problems = problems_for(
        {"Hello", "Missing", "Fuzzy one"}, PO + '\nmsgid "Same"\nmsgstr "Same"\n'
    )
    text = "\n".join(problems)
    assert "missing: 'Missing'" in text
    assert "stale: 'Long text'" in text
    assert "fuzzy: 'Fuzzy one'" in text
    assert "untranslated: 'Same'" in text
    assert "Hello" not in text


def test_ut033_marked_strings_are_found(tmp_path: Any) -> None:
    (tmp_path / "m.py").write_text('_("One")\ngettext_lazy("Two")\nprint("Three")\n')
    assert marked_strings(tmp_path) == {"One", "Two"}


def test_ut034_po_parser_rejects_unknown_lines() -> None:
    with pytest.raises(ValueError):
        parse_po('msgctxt "x"\n')


def test_ut181_built_catalogue_carries_every_translation(tmp_path: Any) -> None:
    # src/common/locale/sw/LC_MESSAGES/django.po; its .mo is built by compilemessages
    po = CATALOGUES[0]
    text = po.read_text(encoding="utf-8")
    assert mo_problems(text, po.with_suffix(".mo")) == []
    stale = mo_problems(
        text + '\nmsgid "New text"\nmsgstr "Maandishi mapya"\n', po.with_suffix(".mo")
    )
    assert len(stale) == 1
    assert "stale for 'New text'" in stale[0]
    assert "compilemessages" in stale[0]
    assert "not built" in mo_problems(text, tmp_path / "django.mo")[0]
