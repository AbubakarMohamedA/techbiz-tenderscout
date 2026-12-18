"""`manage.py compliance_register`: show, and the one-time import of a seed file (§12.3).
All values are made up."""

from __future__ import annotations

from datetime import date
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from tenderscout.db.models import AuditLog, ComplianceItem

pytestmark = [pytest.mark.fr("FR-026"), pytest.mark.django_db]

SEED = """
TAX_COMPLIANCE: true 30/06/2027
ICTA_ACCREDITATION: 'true 31/03/2027 "Systems & Applications, ICTA 3"'
ISO_27001: false
TURNOVER_AVG_3Y: 45000000
"""


def _run(*args: str) -> str:
    out = StringIO()
    call_command("compliance_register", *args, stdout=out)
    return out.getvalue()


def _seed(folder: Path, text: str) -> Path:
    path = folder / "compliance_status.yaml"
    path.write_text(text)
    return path


def test_a_seed_file_is_loaded_audited_and_deleted(tmp_path: Path) -> None:
    path = _seed(tmp_path, SEED)
    out = _run("import", str(path), "--by", "COMPLIANCE_OFFICER")
    assert "4 items" in out
    assert not path.exists()
    tax = ComplianceItem.objects.get(pk="TAX_COMPLIANCE")
    assert (tax.held, tax.valid_until) == (True, date(2027, 6, 30))
    icta = ComplianceItem.objects.get(pk="ICTA_ACCREDITATION")
    assert icta.text_value == "Systems & Applications, ICTA 3"
    assert ComplianceItem.objects.get(pk="ISO_27001").held is False
    assert ComplianceItem.objects.get(pk="TURNOVER_AVG_3Y").number_value == 45000000
    assert AuditLog.objects.filter(actor="COMPLIANCE_OFFICER").count() == 4


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("TAX_COMPLIANCE: true 30/06/2027\nISO_9001: maybe", "ISO_9001"),
        ("TAX_COMPLIANCE: true\nTAX_COMPLIANC: true", "TAX_COMPLIANC"),
        ("TAX_COMPLIANCE: true\nISO_9001:", "ISO_9001"),
        ("- TAX_COMPLIANCE", "KEY: value"),
        ("a: b: c", "YAML"),
    ],
)
def test_a_seed_file_with_a_mistake_changes_nothing_and_stays(
    tmp_path: Path, text: str, problem: str
) -> None:
    path = _seed(tmp_path, text)
    with pytest.raises(CommandError, match=problem):
        _run("import", str(path), "--by", "OWNER")
    assert path.exists()
    assert not ComplianceItem.objects.filter(held__isnull=False).exists()


def test_a_seed_file_that_is_not_there_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(CommandError, match="cannot read"):
        _run("import", str(tmp_path / "compliance_status.yaml"), "--by", "OWNER")


def test_show_prints_the_register() -> None:
    assert "❓ TAX_COMPLIANCE: unknown" in _run("show")
