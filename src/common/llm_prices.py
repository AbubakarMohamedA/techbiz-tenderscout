"""Start-up check between the environment and config/settings.yaml: in API mode every model in use
has a price. Without one its calls would not count towards the budget (blueprint §5.4)."""

from __future__ import annotations

from common.app_config import AppConfig
from common.config_types import EnvSettings
from common.env_reader import ConfigError


def check_llm_prices(env: EnvSettings, config: AppConfig) -> None:
    if env.llm.auth_mode != "api_key":
        return
    llm = env.llm
    models = {llm.model_classify, llm.model_extract, llm.model_draft, llm.model_qa}
    missing = sorted(models - set(config.settings.llm.prices_usd_per_million))
    if missing:
        raise ConfigError(
            [
                f"settings.yaml: llm.prices_usd_per_million has no price for {model}"
                for model in missing
            ]
        )
