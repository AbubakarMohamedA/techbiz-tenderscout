"""Load config/keywords.yaml, methods.yaml and settings.yaml into typed models at start-up.

Files are read with yaml.safe_load (no tags that build objects or run code). Every problem is
reported with the file name and the path of the bad key. Pydantic's copy of the input is dropped;
only the duplicate checks name the entry concerned (keywords, portal values: not secret).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

from common.app_config_models import (
    METHOD_CODES,
    KeywordsConfig,
    MethodsConfig,
    SettingsConfig,
)
from common.env_reader import ConfigError

__all__ = [
    "METHOD_CODES",
    "AppConfig",
    "KeywordsConfig",
    "MethodsConfig",
    "SettingsConfig",
    "load_app_config",
]


@dataclass(frozen=True)
class AppConfig:
    keywords: KeywordsConfig
    methods: MethodsConfig
    settings: SettingsConfig


def _read(path: Path, problems: list[str]) -> dict[str, Any] | None:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError:
        problems.append(f"{path.name}: cannot be read")
        return None
    except yaml.YAMLError as exc:
        where = getattr(exc, "problem_mark", None)
        line = f" (line {where.line + 1})" if where is not None else ""
        problems.append(f"{path.name}: not valid YAML{line}")
        return None
    if not isinstance(data, dict):
        problems.append(f"{path.name}: the top level must be a mapping")
        return None
    return data


def _validate[M: BaseModel](
    model: type[M], path: Path, problems: list[str]
) -> M | None:
    data = _read(path, problems)
    if data is None:
        return None
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        for error in exc.errors(include_input=False, include_url=False):
            where = ".".join(str(part) for part in error["loc"]) or "(top level)"
            problems.append(f"{path.name}: {where}: {error['msg']}")
        return None


def load_app_config(directory: Path) -> AppConfig:
    """Load the three files from `directory`, or raise ConfigError naming every problem."""
    problems: list[str] = []
    keywords = _validate(KeywordsConfig, directory / "keywords.yaml", problems)
    methods = _validate(MethodsConfig, directory / "methods.yaml", problems)
    settings = _validate(SettingsConfig, directory / "settings.yaml", problems)
    if keywords is None or methods is None or settings is None:
        raise ConfigError(problems)
    return AppConfig(keywords=keywords, methods=methods, settings=settings)
