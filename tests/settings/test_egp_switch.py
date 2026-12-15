"""EGP_ENABLED (Appendix B, blueprint 3.6) is read as a typed setting: on by default, `false`
switches it off, anything else is refused at start-up. The adapter honours it in FR-011."""

from __future__ import annotations

import pytest

from common.env import load_env_settings
from tests.settings.envfiles import dev_values, problems_of

pytestmark = pytest.mark.fr("FR-001")


def test_egp_is_enabled_by_default() -> None:
    values = dev_values()
    values.pop("EGP_ENABLED", None)
    assert load_env_settings(values).crawl.egp_enabled is True


def test_egp_can_be_switched_off() -> None:
    values = dev_values() | {"EGP_ENABLED": "false"}
    assert load_env_settings(values).crawl.egp_enabled is False


def test_egp_switch_refuses_other_values() -> None:
    problems = problems_of(dev_values() | {"EGP_ENABLED": "maybe"})
    assert any("EGP_ENABLED" in problem for problem in problems), problems
