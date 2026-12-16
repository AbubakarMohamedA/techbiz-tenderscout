"""Load the first values from `compliance_status.yaml`, once, and delete the file (§12.3).

The file is on the server only. Each line is an item and what follows its key in `/comply`:
`TAX_COMPLIANCE: true 30/06/2027`.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from django.db import transaction

from tenderscout.catalogue.store import add_to_register
from tenderscout.compliance.command import NotClear, split_key
from tenderscout.compliance.items import ITEMS
from tenderscout.compliance.register import set_status
from tenderscout.db.models import ComplianceItem


def import_seed(path: Path, *, actor: str) -> int:
    """All lines or none. Returns how many items were loaded; the file is deleted after that."""
    lines = _read(path)
    with transaction.atomic():
        add_to_register(set(ITEMS))
        known = set(ComplianceItem.objects.values_list("pk", flat=True))
        for name, value in lines.items():
            key, _ = split_key(name)
            if key not in known:
                raise NotClear(f"{key} is not an item of the register.")
            set_status(key, value, actor=actor)
    path.unlink()
    return len(lines)


def _read(path: Path) -> dict[str, str]:
    try:
        values = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError, UnicodeDecodeError:
        raise NotClear(f"cannot read {path}") from None
    except yaml.YAMLError:
        raise NotClear(f"{path} is not valid YAML") from None
    if not isinstance(values, dict):
        raise NotClear(f"{path} must have lines like KEY: value")
    return {str(key): _as_typed(value) for key, value in values.items()}


def _as_typed(value: object) -> str:
    """YAML reads `true` and figures itself; `/comply` wants them as they were typed."""
    if value is None:
        return ""
    return str(value).lower() if isinstance(value, bool) else str(value)
