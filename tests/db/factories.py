"""Small helpers for the database tests: models looked up by name, minimal valid rows, and
foreign keys checked at once instead of at commit (Django makes them DEFERRABLE)."""

from __future__ import annotations

from typing import Any

from django.apps import apps
from django.db import connection

SHA_A = "a" * 64
SHA_B = "b" * 64


def model(name: str) -> Any:
    return apps.get_model("tenderscout", name)


def check_foreign_keys_now() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")


def make_tender(**values: Any) -> Any:
    return model("Tender").objects.create(**({"title": "Supply of a system"} | values))


def make_document(tender: Any, **values: Any) -> Any:
    defaults = {"tender": tender, "storage_key": "docs/x.pdf", "sha256": SHA_A}
    return model("Document").objects.create(**(defaults | values))


def make_requirement(tender: Any) -> Any:
    return model("Requirement").objects.create(
        tender=tender, stage="MANDATORY", text="Valid tax compliance certificate"
    )


def make_fact(tender: Any, **values: Any) -> Any:
    defaults = {
        "tender": tender,
        "key": "closing_at",
        "state": "STATED",
        "source_kind": "TDS",
        "precedence": 3,
    }
    return model("TenderFact").objects.create(**(defaults | values))
