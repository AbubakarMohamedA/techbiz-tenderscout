"""The keyword stage (§9.1 step 1). The words and how they match are the category gate's."""

from __future__ import annotations

from common.app_config_models import KeywordsConfig
from tenderscout.portals.gate import Rules, Verdict


def candidate(keywords: KeywordsConfig, text: str) -> bool:
    """Whether Claude is asked: an include word is left when the excluded phrases are out."""
    return Rules(keywords).by_words(text).verdict is Verdict.KEEP
