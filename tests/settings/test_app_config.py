"""config/keywords.yaml, methods.yaml and settings.yaml parse into typed models.

Sources: blueprint Appendix C (keywords), §9.7 (methods) and §18.3 (settings).
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from common.app_config import (
    METHOD_CODES,
    AppConfig,
    KeywordsConfig,
    MethodsConfig,
    SettingsConfig,
    load_app_config,
)
from common.env import ConfigError

pytestmark = pytest.mark.fr("FR-001")

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
BLUEPRINT = ROOT / "docs" / "blueprint.md"


@pytest.fixture
def config_copy(tmp_path: Path) -> Path:
    for name in ("keywords.yaml", "methods.yaml", "settings.yaml"):
        shutil.copy(CONFIG_DIR / name, tmp_path / name)
    return tmp_path


def _problems(directory: Path) -> list[str]:
    with pytest.raises(ConfigError) as caught:
        load_app_config(directory)
    return caught.value.problems


def _replace(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"fixture text not found: {old!r}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_shipped_files_parse_into_typed_models() -> None:
    config = load_app_config(CONFIG_DIR)
    assert isinstance(config, AppConfig)
    assert isinstance(config.keywords, KeywordsConfig)
    assert isinstance(config.methods, MethodsConfig)
    assert isinstance(config.settings, SettingsConfig)


def _appendix_c_list(heading: str) -> set[str]:
    """The comma-separated list under a bold heading in blueprint Appendix C."""
    text = BLUEPRINT.read_text(encoding="utf-8")
    appendix = text.split("### Appendix C", 1)[1].split("### Appendix D", 1)[0]
    line = appendix.split(f"**{heading}", 1)[1].split("\n", 2)[1]
    # Notes in brackets, e.g. "(hardware-only)", explain an entry; they are not wording.
    return {re.sub(r"\s*\(.*?\)", "", item).strip() for item in line.split(",")}


def test_keywords_match_appendix_c() -> None:
    keywords = load_app_config(CONFIG_DIR).keywords
    assert set(keywords.include) == _appendix_c_list("Include")
    assert set(keywords.registration_call) == _appendix_c_list("Registration-call")
    assert set(keywords.exclude) == _appendix_c_list("Exclude patterns")
    assert "software" in keywords.include
    assert "prequalification" in keywords.registration_call


def test_methods_cover_every_method_code_of_section_9_7() -> None:
    methods = load_app_config(CONFIG_DIR).methods.methods
    assert set(methods) == set(METHOD_CODES)
    assert methods["RFQ"].label == "🔒 RFQ"
    assert methods["RFQ"].invitation_only
    assert methods["RESTRICTED"].invitation_only
    assert not methods["OPEN"].invitation_only
    assert methods["EOI"].label == "EOI → RFP"
    assert methods["SINGLE_SOURCE_INTENT"].act_now
    assert methods["DIRECT"].handling == "LOG_ONLY"


def test_portal_method_values_map_to_one_code() -> None:
    methods = load_app_config(CONFIG_DIR).methods
    assert methods.code_for("Request for Quotation") == "RFQ"
    assert methods.code_for("  open TENDER ") == "OPEN"
    assert methods.code_for("Something new") is None


def test_settings_hold_blueprint_defaults() -> None:
    settings = load_app_config(CONFIG_DIR).settings
    assert settings.classifier.accept_confidence == 0.6
    assert settings.classifier.possible_min_confidence == 0.4
    assert settings.checklists.checklist_core_pct == 50
    assert settings.checklists.checklist_common_pct == 20
    assert sum(settings.fit_score.weights.model_dump().values()) == pytest.approx(1)
    assert settings.estimated_score.score_subjective_assumed_pct == 70
    assert settings.auto_watch.enabled
    assert settings.auto_watch.verdicts == ["ELIGIBLE"]
    assert settings.drafts.draft_for_not_eligible is False
    assert settings.drafts.draft_rfq_if_not_registered is False
    assert settings.schedule.catch_up == ["0 2 * * *", "0 4 * * *"]
    assert settings.schedule.midday_check.enabled is False
    assert settings.recipients.roles["BID_MANAGER"].verdicts == [
        "ELIGIBLE",
        "ELIGIBLE_WITH_GAPS",
        "NEEDS_REVIEW",
        "NOT_ELIGIBLE",
    ]


def test_models_are_immutable() -> None:
    settings = load_app_config(CONFIG_DIR).settings
    with pytest.raises(ValueError):
        settings.auto_watch.enabled = False  # type: ignore[misc]


@pytest.mark.parametrize(
    ("name", "old", "new", "expected"),
    [
        ("settings.yaml", "auto_watch:", "auto_wach:", "auto_wach"),
        ("settings.yaml", "accept_confidence: 0.6", "accept_confidence: high", ""),
        ("settings.yaml", "technical_estimate: 0.40", "technical_estimate: 0.90", ""),
        ("settings.yaml", "checklist_common_pct: 20", "checklist_common_pct: 60", ""),
        ("settings.yaml", "verdicts: [ELIGIBLE]", "verdicts: [MAYBE]", "verdicts"),
        ("settings.yaml", '- "0 2 * * *"', '- "0 26 * * *"', "catch_up"),
        ("methods.yaml", "  DESIGN:", "  DESIGNS:", "DESIGN"),
        ("methods.yaml", "handling: LOG_ONLY", "handling: SHRUG", "handling"),
        ("keywords.yaml", "  - borehole", "  - software", "software"),
        ("keywords.yaml", "  - borehole", "  - ''", "exclude"),
    ],
)
def test_invalid_yaml_is_rejected_naming_the_file(
    config_copy: Path, name: str, old: str, new: str, expected: str
) -> None:
    _replace(config_copy / name, old, new)
    problems = _problems(config_copy)
    assert all(p.startswith(name) for p in problems), problems
    assert expected in " ".join(problems)


def test_portal_value_mapped_to_two_methods_is_rejected(config_copy: Path) -> None:
    _replace(
        config_copy / "methods.yaml",
        '      - "Direct Procurement"',
        '      - "Direct Procurement"\n      - "Open Tender"',
    )
    assert any("open tender" in p for p in _problems(config_copy))


def test_yaml_syntax_error_and_missing_file(config_copy: Path) -> None:
    (config_copy / "keywords.yaml").write_text("include: [unclosed\n")
    (config_copy / "methods.yaml").unlink()
    problems = _problems(config_copy)
    assert any(p.startswith("keywords.yaml: not valid YAML") for p in problems)
    assert "methods.yaml: cannot be read" in problems


def test_yaml_tags_cannot_run_code(config_copy: Path) -> None:
    (config_copy / "keywords.yaml").write_text(
        "include: !!python/object/apply:os.system ['true']\n"
    )
    assert any(p.startswith("keywords.yaml") for p in _problems(config_copy))


def test_top_level_must_be_a_mapping(config_copy: Path) -> None:
    (config_copy / "settings.yaml").write_text("- just\n- a list\n")
    assert "settings.yaml: the top level must be a mapping" in _problems(config_copy)
