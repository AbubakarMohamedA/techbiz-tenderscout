"""Which catalogue items a requirement asks for, whatever its wording (§15.5 step 4).

Rules only, no Claude. What no rule recognises is reported, not guessed.
"""

from __future__ import annotations

import re

from tenderscout.catalogue.definitions import Rule, definitions

UNDECIDED = "OTHER_"  # the types of §10.3 that say only the stage


def match(requirement_type: str | None, text: str) -> tuple[set[str], bool]:
    """The keys of the items asked for, and whether the requirement was recognised. It can be
    recognised and ask for nothing: a product requirement, or "tender security: not required"."""
    defs = definitions()
    if requirement_type in defs.not_in_catalogue:
        return set(), True
    asked = {k for k, r in defs.rules.items() if _asks(r, requirement_type, text)}
    keys = {key for key in asked if not _found(defs.rules[key].unless, text)}
    if asked:
        return keys, True
    if requirement_type is None or _needs_wording(requirement_type):
        return set(), False
    return {requirement_type}, True  # a type the catalogue does not have yet


def ruled_out(requirement_type: str | None, text: str) -> set[str]:
    """The items that a requirement is about, but does not ask for: "tender security: not
    required". A person should see its words, as the wording rules can be wrong."""
    rules = definitions().rules
    about = {k for k, r in rules.items() if _asks(r, requirement_type, text)}
    return {key for key in about if _found(rules[key].unless, text)}


def _needs_wording(requirement_type: str) -> bool:
    return (
        requirement_type.startswith(UNDECIDED)
        or requirement_type in definitions().broad
    )


def _asks(rule: Rule, requirement_type: str | None, text: str) -> bool:
    if requirement_type in rule.types:
        return True
    by_wording = (
        requirement_type is None
        or requirement_type.startswith(UNDECIDED)
        or requirement_type in rule.also
    )
    return by_wording and _found(rule.wording, text)


def _found(patterns: list[re.Pattern[str]], text: str) -> bool:
    return any(pattern.search(text) for pattern in patterns)
