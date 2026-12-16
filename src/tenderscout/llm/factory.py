"""The client for the configured mode. Switching LLM_AUTH_MODE needs no code change (§5.4).

Only the runner calls it: a call outside the queue would have no saved task and no budget check.
"""

from __future__ import annotations

from functools import cache

import anthropic
from django.conf import settings

from tenderscout.llm.client import CALL_TIMEOUT_S, LLMClient, Meter
from tenderscout.llm.client_api import ApiClient
from tenderscout.llm.client_subscription import SubscriptionClient


@cache
def _sdk(api_key: str) -> anthropic.Anthropic:
    """One connection pool per process. It retries short faults twice by itself."""
    return anthropic.Anthropic(api_key=api_key, timeout=CALL_TIMEOUT_S, max_retries=2)


def make_client(meter: Meter) -> LLMClient:
    env = settings.TENDERSCOUT_ENV
    if env.llm.auth_mode == "api_key":
        return ApiClient(
            sdk=_sdk(env.llm.api_key),
            prices=settings.TENDERSCOUT_CONFIG.settings.llm.prices_usd_per_million,
            max_input_tokens=env.llm.max_input_tokens,
            meter=meter,
        )
    return SubscriptionClient(
        oauth_token=env.llm.oauth_token,
        time_zone=env.tz,
        max_input_tokens=env.llm.max_input_tokens,
        meter=meter,
    )
