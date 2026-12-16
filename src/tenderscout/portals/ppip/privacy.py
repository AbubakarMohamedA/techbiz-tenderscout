"""What of a PPIP record the bot keeps (§3.2): business data only.

PPIP's tender JSON carries the account of the officer who published it (name, phone, e-mail, ID
number), bidders and team members. None of that is needed or allowed, so it is removed before a
record is stored anywhere, and before a recorded sample becomes a test fixture.
"""

from __future__ import annotations

from typing import Any

PRIVATE_KEYS = frozenset(
    {
        # people and their accounts
        "created_by",
        "updated_by",
        "deleted_by",
        "disabled_by",
        "declined_by",
        "approved_by",
        "username",
        "id_number",
        "validation_token",
        # contact details, also of entities: a person's address can stand behind them
        "email",
        "alt_email",
        "phone",
        "telephone",
        "physical_address",
        "postal_address",
        "pin",
        # lists of people and firms
        "bidders",
        "directors",
        "subscribers",
        "team_members",
    }
)


def scrub(value: Any) -> Any:
    """A copy without the private keys, at any depth."""
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items() if k not in PRIVATE_KEYS}
    if isinstance(value, list):
        return [scrub(item) for item in value]
    return value
