"""
Module name   : tests.support.tokens
Purpose       : Test helper: access tokens signed by a throwaway key pair, like the IdP's.
Description   : Uses tools/dev_idp.py with the key directory of config.settings.test
                (TEST_KEYS_DIR, outside the repository), so tests never touch .dev-idp/.
                forged() returns a token whose signature does not match.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SEC-01      Requirements : REQ-TBD
Unit tests    : (helper)
Hard-coding approval : none
Sample execute: token("citizen-demo-001", scope="applications:read")

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from typing import Any

from django.conf import settings

from dev_idp import issue_token


def token(subject: str = "citizen-demo-001", **kwargs: Any) -> str:
    return issue_token(subject, directory=settings.TEST_KEYS_DIR, **kwargs)


def forged(subject: str = "citizen-demo-001") -> str:
    head, body, _signature = token(subject).split(".")
    return f"{head}.{body}.{'A' * 86}"


def bearer(value: str) -> dict[str, Any]:
    return {"HTTP_AUTHORIZATION": f"Bearer {value}"}
