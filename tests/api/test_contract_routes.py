"""
Module name   : tests.api.test_contract_routes
Purpose       : The routes the service serves are exactly the paths in api/openapi.yaml (IT-110, IT-111).
Description   : The hand-written contract is the source of truth (3D §5.3.4 "Publishing";
                S3-API-01). This test reads the path keys of api/openapi.yaml (no YAML library
                needed: two-space-indented keys under "paths:") and compares them with the URL
                resolver, with the version segment set to v1. It also checks the contract's
                problem codes equal the error catalogue.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 API-01      Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest tests/api/test_contract_routes.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from django.urls import URLPattern, URLResolver, get_resolver

from common.errors import CATALOGUE

CONTRACT = Path(__file__).resolve().parents[2] / "api" / "openapi.yaml"


def _contract_paths() -> set[str]:
    text = CONTRACT.read_text(encoding="utf-8")
    block = text.split("\npaths:\n", 1)[1].split("\ncomponents:\n", 1)[0]
    return set(re.findall(r"^  (/[^:]+):$", block, flags=re.MULTILINE))


def _served(patterns: Sequence[Any], prefix: str = "") -> set[str]:
    out: set[str] = set()
    for entry in patterns:
        if isinstance(entry, URLResolver):
            out |= _served(entry.url_patterns, prefix + str(entry.pattern))
        elif isinstance(entry, URLPattern):
            out.add("/" + (prefix + str(entry.pattern)).replace("<str:version>", "v1"))
    return out


def test_it110_routes_equal_contract_paths() -> None:
    assert _served(get_resolver().url_patterns) == _contract_paths()


def test_it111_contract_problem_codes_equal_the_catalogue() -> None:
    text = CONTRACT.read_text(encoding="utf-8")
    enum = text.split("        code:\n", 1)[1].split("        details:", 1)[0]
    codes = set(re.findall(r"- ([A-Z_]+)", enum))
    assert codes == set(CATALOGUE)
