"""LLM_AUTH_MODE chooses the client, and API mode needs a price for every model in use."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from django.conf import settings

from common.app_config import load_app_config
from common.env import ConfigError, load_env_settings
from common.llm_prices import check_llm_prices
from tenderscout.llm import factory
from tenderscout.llm.client_api import ApiClient
from tenderscout.llm.client_subscription import SubscriptionClient
from tests.llm.conftest import LlmEnv
from tests.settings.envfiles import deployed_values

pytestmark = pytest.mark.fr("FR-005")

CONFIG = Path(__file__).resolve().parents[2] / "config"
real_make_client = factory.make_client  # taken before the fake replaces it


@pytest.mark.parametrize(
    ("mode", "kind"), [("subscription", SubscriptionClient), ("api_key", ApiClient)]
)
def test_the_mode_chooses_the_client(
    llm_env: LlmEnv, mode: str, kind: type[object]
) -> None:
    llm_env(auth_mode=mode)
    client = real_make_client(lambda usage: None)
    assert isinstance(client, kind)
    assert client.mode == mode


def test_every_default_model_has_a_price(tmp_path: Path) -> None:
    env = load_env_settings(deployed_values("production", tmp_path))
    assert env.llm.auth_mode == "api_key"
    check_llm_prices(env, load_app_config(CONFIG))


def test_a_model_without_a_price_stops_the_start_in_api_mode(tmp_path: Path) -> None:
    """Without a price its calls would not count towards the budget."""
    env = load_env_settings(
        deployed_values("production", tmp_path) | {"LLM_MODEL_QA": "claude-new-9"}
    )
    with pytest.raises(ConfigError) as caught:
        check_llm_prices(env, settings.TENDERSCOUT_CONFIG)
    assert "claude-new-9" in str(caught.value)
    subscription = replace(env, llm=replace(env.llm, auth_mode="subscription"))
    check_llm_prices(subscription, settings.TENDERSCOUT_CONFIG)
