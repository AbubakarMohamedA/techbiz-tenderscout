"""
Module name   : tests.integration.conftest
Purpose       : Use the throwaway database prepared by tools/test-int.sh as it is.
Description   : pytest-django normally creates a test database; here the schema, procedures
                and synthetic seed come from the real SQL migrations, and the connection is the
                EXECUTE-only service login, which may not create anything (3D §4.4 item 4).
                django_db_setup is therefore a no-op, as pytest-django documents for an
                existing database. Every test is skipped unless the SQL driver is configured.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 TST-02      Requirements : REQ-TBD
Unit tests    : (fixtures)
Hard-coding approval : none
Sample execute: tools/test-int.sh

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from pathlib import Path

import pytest
from django.conf import settings


@pytest.fixture(scope="session")
def django_db_setup() -> None:
    """The database already exists (tools/test-int.sh); create nothing."""


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip this folder's tests (only) unless the SQL driver is configured."""
    if settings.SERVICE_CONFIG.data_driver == "sql":
        return
    skip = pytest.mark.skip(reason="needs tools/test-int.sh (SQL driver)")
    here = Path(__file__).parent
    for item in items:
        if item.path.is_relative_to(here):
            item.add_marker(skip)
