"""Models and migrations agree, and the custom user model lives in its §7-named table."""

from __future__ import annotations

from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

pytestmark = pytest.mark.fr("FR-001")


@pytest.mark.django_db
def test_no_model_change_lacks_a_migration() -> None:
    out = StringIO()
    call_command("makemigrations", "--check", "--dry-run", stdout=out)
    assert "No changes detected" in out.getvalue()


def test_custom_user_model_and_table() -> None:
    user = get_user_model()
    assert user._meta.label == "tenderscout.User"
    assert user._meta.db_table == "app_user"
