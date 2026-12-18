"""Typed, immutable models of config/keywords.yaml, methods.yaml and settings.yaml.

Unknown keys are refused (a typo must not be ignored silently), values are checked against the
blueprint's ranges, and the models are frozen after loading.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from common.cron import is_valid_cron

METHOD_CODES = (
    "OPEN", "EOI", "RFP", "RFQ", "RESTRICTED", "REGISTRATION", "TWO_STAGE", "FRAMEWORK",
    "SINGLE_SOURCE_INTENT", "DIRECT", "NEGOTIATION", "E_AUCTION", "DESIGN", "OTHER",
)  # fmt: skip
Verdict = Literal["ELIGIBLE", "ELIGIBLE_WITH_GAPS", "NEEDS_REVIEW", "NOT_ELIGIBLE"]
Role = Literal[
    "BID_MANAGER", "BID_CONTRIBUTOR", "COMPLIANCE_OFFICER", "SYSTEM_ADMIN", "VIEWER"
]
Handling = Literal[
    "FULL_PIPELINE", "EOI_DRAFT", "INVITATION_ONLY", "REGISTRATION", "STAGE_ONE_DRAFT",
    "FRAMEWORK", "RESPONSE_LETTER", "LOG_ONLY", "SUBMITTED_ONLY", "ALERT_ONLY",
    "DESIGN_BRIEF", "PER_NOTICE",
]  # fmt: skip
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Share = Annotated[float, Field(ge=0, le=1)]
Pct = Annotated[int, Field(ge=0, le=100)]
Days = Annotated[int, Field(ge=0, le=365)]
Email = Annotated[str, StringConstraints(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


def _cron(value: str) -> str:
    if not is_valid_cron(value):
        raise ValueError("not a valid cron expression (five numeric fields)")
    return value


Cron = Annotated[str, AfterValidator(_cron)]


def _normal(text: str) -> str:
    """Case- and spacing-insensitive form used to compare names and portal values."""
    return " ".join(text.casefold().split())


def _no_duplicates(items: list[str], name: str) -> list[str]:
    seen: set[str] = set()
    for item in items:
        if item.casefold() in seen:
            raise ValueError(f"{name} lists {item!r} twice")
        seen.add(item.casefold())
    return items


class Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class KeywordsConfig(Frozen):
    include: list[Text] = Field(min_length=1)  # Appendix C
    include_more: list[Text] = Field(default_factory=list)  # ours (ADR 0037)
    registration_call: list[Text] = Field(min_length=1)
    exclude: list[Text] = Field(min_length=1)

    @model_validator(mode="after")
    def _distinct(self) -> KeywordsConfig:
        for name in ("registration_call", "exclude"):
            _no_duplicates(getattr(self, name), name)
        include = [*self.include, *self.include_more]
        _no_duplicates(include, "include")
        both = {i.casefold() for i in include} & {e.casefold() for e in self.exclude}
        if both:
            raise ValueError(f"in both include and exclude: {', '.join(sorted(both))}")
        return self


class Method(Frozen):
    label: Text
    name: Text
    act_sections: Text
    invitation_only: bool
    handling: Handling
    act_now: bool
    portal_values: list[Text]


class MethodsConfig(Frozen):
    methods: dict[str, Method]

    @model_validator(mode="after")
    def _complete(self) -> MethodsConfig:
        if set(self.methods) != set(METHOD_CODES):
            missing = sorted(set(METHOD_CODES) - set(self.methods))
            unknown = sorted(set(self.methods) - set(METHOD_CODES))
            raise ValueError(f"method codes: missing {missing}, unknown {unknown}")
        values = [v for m in self.methods.values() for v in m.portal_values]
        _no_duplicates([_normal(v) for v in values], "portal_values")
        return self

    def code_for(self, portal_value: str) -> str | None:
        """The method code for a portal's procurement-method text, or None if unknown."""
        wanted = _normal(portal_value)
        for code, method in self.methods.items():
            if any(_normal(v) == wanted for v in method.portal_values):
                return code
        return None


class MiddayCheck(Frozen):
    enabled: bool
    cron: Cron


class Schedule(Frozen):
    portfolio_reindex: Cron
    catch_up: list[Cron]
    history: Cron
    reminders: Cron
    weekly_digest: Cron
    catalogue_refresh: Cron
    midday_check: MiddayCheck


class Classifier(Frozen):
    accept_confidence: Share
    possible_min_confidence: Share
    wait_minutes: Annotated[int, Field(ge=0, le=120)]

    @model_validator(mode="after")
    def _ordered(self) -> Classifier:
        if self.possible_min_confidence > self.accept_confidence:
            raise ValueError(
                "possible_min_confidence must not exceed accept_confidence"
            )
        return self


class Dedupe(Frozen):
    title_similarity: Share


class VerdictRules(Frozen):
    needs_review_below_confidence: Share


WEIGHT_SUM_TOLERANCE = 1e-6


class FitWeights(Frozen):
    technical_estimate: Share
    domain_similarity: Share
    entity_history: Share
    time_feasibility: Share
    value_fit: Share

    @model_validator(mode="after")
    def _sum_to_one(self) -> FitWeights:
        if abs(sum(self.model_dump().values()) - 1) > WEIGHT_SUM_TOLERANCE:
            raise ValueError("fit_score weights must add up to 1")
        return self


class KesRange(Frozen):
    min: Annotated[int, Field(ge=0)]
    max: Annotated[int, Field(ge=0)]

    @model_validator(mode="after")
    def _ordered(self) -> KesRange:
        if self.min > self.max:
            raise ValueError("min must not exceed max")
        return self


class FitScore(Frozen):
    weights: FitWeights
    time_feasibility_full_days: Days
    value_sweet_spot_kes: KesRange


class EstimatedScore(Frozen):
    score_subjective_assumed_pct: Pct
    focus_min_score: Pct | None = None


class Drafts(Frozen):
    draft_for_not_eligible: bool
    draft_rfq_if_not_registered: bool


class AutoWatch(Frozen):
    enabled: bool
    verdicts: list[Verdict]
    include_rfq_if_registered: bool
    delay_hours: Annotated[int, Field(ge=0, le=720)]


class Capacity(Frozen):
    max_concurrent_bids: Annotated[int, Field(ge=1, le=50)]
    clash_window_days: Days


class Checklists(Frozen):
    checklist_core_pct: Pct
    checklist_common_pct: Pct
    min_examples_for_own_checklist: Annotated[int, Field(ge=1)]

    @model_validator(mode="after")
    def _ordered(self) -> Checklists:
        if self.checklist_common_pct >= self.checklist_core_pct:
            raise ValueError("checklist_common_pct must be below checklist_core_pct")
        return self


class Holiday(Frozen):
    date: dt.date
    name: Text


class DeadlineBoard(Frozen):
    bands_days: list[Days]
    first_night_closing_within_days: Days
    extra_holidays: list[Holiday]


class Reminders(Frozen):
    closing_hours_before: list[Annotated[int, Field(ge=1, le=24 * 60)]]
    event_days_before: list[Days]
    bid_validity_days_before: Days
    security_days_before: Days
    register_days_before: list[Days]


class RfqTargets(Frozen):
    recent_months: Annotated[int, Field(ge=1, le=36)]
    recent_weight: Annotated[float, Field(ge=0)]
    earlier_weight: Annotated[float, Field(ge=0)]
    value_band_weight: Annotated[float, Field(ge=0)]


class BuyerMap(Frozen):
    open_tender_weight: Annotated[float, Field(ge=0)]
    register_now_top: Annotated[int, Field(ge=1)]
    website_check_top_entities: Annotated[int, Field(ge=0)]


class RoleRecipients(Frozen):
    verdicts: list[Verdict]
    deadline_board: bool
    emails: list[Email]

    @property
    def hears_of_tenders(self) -> bool:
        return bool(self.verdicts) or self.deadline_board


class Monitoring(Frozen):
    run_missed_hours: Annotated[int, Field(ge=1, le=24 * 14)]
    extraction_failure_pct: Pct


class Backup(Frozen):
    """§16: a PostgreSQL dump every night, kept `keep_days` (FR-049, ADR 0053)."""

    cron: Cron
    keep_days: Annotated[int, Field(ge=1, le=366)]
    folder: Annotated[str, Field(pattern=r"^/\S+$")]


class Recipients(Frozen):
    roles: dict[Role, RoleRecipients]


Usd = Annotated[Decimal, Field(ge=0, le=1_000)]


class TokenPrices(Frozen):
    """USD per million tokens."""

    input: Usd
    output: Usd
    cache_write: Usd
    cache_hit: Usd


class LongPromptPrices(TokenPrices):
    above_tokens: Annotated[int, Field(ge=1)]


class ModelPrices(TokenPrices):
    long_prompt: LongPromptPrices | None = None


class LlmSettings(Frozen):
    prices_usd_per_million: dict[Text, ModelPrices]


class SettingsConfig(Frozen):
    schedule: Schedule
    llm: LlmSettings
    classifier: Classifier
    dedupe: Dedupe
    verdict: VerdictRules
    fit_score: FitScore
    estimated_score: EstimatedScore
    drafts: Drafts
    auto_watch: AutoWatch
    capacity: Capacity
    checklists: Checklists
    deadline_board: DeadlineBoard
    reminders: Reminders
    rfq_targets: RfqTargets
    buyer_map: BuyerMap
    monitoring: Monitoring
    backup: Backup
    recipients: Recipients
