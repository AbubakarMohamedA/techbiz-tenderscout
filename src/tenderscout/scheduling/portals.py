"""The two portals as people know them, and which of them the bot reads."""

from __future__ import annotations

from django.conf import settings

PORTAL_NAMES = {"PPIP": "PPIP", "EGP": "e-GP"}


def enabled_portals() -> tuple[str, ...]:
    """PPIP first, then e-GP unless its adapter is switched off (§3.1.1)."""
    enabled = settings.TENDERSCOUT_ENV.crawl.egp_enabled
    return ("PPIP", "EGP") if enabled else ("PPIP",)
