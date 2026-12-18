"""Load and check the bot's environment settings (blueprint Appendix B) before Django starts.

load_env_settings() turns the environment into one frozen EnvSettings, or raises ConfigError
listing every problem by variable name (never the value). Names are those of Appendix B; the
web settings that have no name there use the TENDERSCOUT_ prefix. Defaults are the
blueprint's. Rules that depend on other values (credentials of an enabled channel, the Claude
key unless Claude is off) and the safety rules for staging and production live in env_rules.
"""

from __future__ import annotations

import secrets
from collections.abc import Mapping
from datetime import date, time

from common.config_types import (
    DEPLOYED_ENVIRONMENTS,
    CrawlConfig,
    EmbeddingConfig,
    EnvSettings,
    GithubConfig,
    LlmConfig,
    PipelineConfig,
    SafetyConfig,
    ServicesConfig,
    StorageConfig,
    WebConfig,
)
from common.env_notify import read_notify
from common.env_reader import ConfigError, EnvReader, read_env_file
from common.env_rules import check_rules

__all__ = ["ConfigError", "load_env_settings", "read_env_file"]

ENVIRONMENTS = ("dev", *DEPLOYED_ENVIRONMENTS)
CATEGORIES = ("CONSULTANCY_SERVICES", "NON_CONSULTANCY_SERVICES", "GOODS", "WORKS")
P = "TENDERSCOUT_"
MAX_DAY_S = 86_400


def _web(r: EnvReader, deployed: bool) -> WebConfig:
    secret_key = r.secret(f"{P}SECRET_KEY")
    if not secret_key and not deployed:
        # dev only: a new key per process, never stored
        secret_key = secrets.token_urlsafe(64)
    hosts = tuple(
        h.strip() for h in r.text(f"{P}ALLOWED_HOSTS").split(",") if h.strip()
    )
    return WebConfig(
        secret_key=secret_key,
        allowed_hosts=hosts,
        tls_mode=r.choice(f"{P}TLS_MODE", ("off", "service", "proxy"), "off"),
        num_proxies=r.integer(f"{P}NUM_PROXIES", 0, 0, 5),
        log_level=r.choice(
            f"{P}LOG_LEVEL", ("DEBUG", "INFO", "WARNING", "ERROR"), "INFO"
        ),
        ip_per_min=r.integer(f"{P}RATE_LIMIT_IP_PER_MIN", 1000, 1, 10_000),
        user_per_min=r.integer(f"{P}RATE_LIMIT_USER_PER_MIN", 100, 1, 10_000),
        db_conn_max_age=r.integer(f"{P}DB_CONN_MAX_AGE", 60, 0, 600),
    )


def _crawl(r: EnvReader) -> CrawlConfig:
    # Rule R1 (blueprint §3.1): at most one page every 3-8 s, so nothing below 3 s.
    return CrawlConfig(
        headless=r.boolean("HEADLESS", True),
        min_delay_s=r.number("CRAWL_MIN_DELAY_S", 3, 3, 3600),
        max_delay_s=r.number("CRAWL_MAX_DELAY_S", 8, 3, 3600),
        user_agent_suffix=r.text("CRAWL_USER_AGENT_SUFFIX"),
        egp_enabled=r.boolean("EGP_ENABLED", True),
    )


def _llm(r: EnvReader) -> LlmConfig:
    return LlmConfig(
        auth_mode=r.choice("LLM_AUTH_MODE", ("subscription", "api_key"), None),
        production_mode=r.choice(
            "LLM_PRODUCTION_MODE", ("full", "light", "off"), "full"
        ),
        oauth_token=r.secret("CLAUDE_CODE_OAUTH_TOKEN"),
        api_key=r.secret("ANTHROPIC_API_KEY"),
        model_classify=r.text("LLM_MODEL_CLASSIFY", "claude-haiku-5-5"),
        model_extract=r.text("LLM_MODEL_EXTRACT", "claude-sonnet-5-5"),
        model_draft=r.text("LLM_MODEL_DRAFT", "claude-opus-5-5"),
        model_qa=r.text("LLM_MODEL_QA", "claude-sonnet-5-5"),
        max_input_tokens=r.integer("LLM_MAX_INPUT_TOKENS", 60_000, 1_000, 1_000_000),
        limit_retry_minutes=r.integer("LLM_LIMIT_RETRY_MINUTES", 30, 1, 1440),
        min_seconds_between_tasks=r.number(
            "LLM_MIN_SECONDS_BETWEEN_TASKS", 0, 0, MAX_DAY_S
        ),
        max_tasks_per_window=r.integer("LLM_MAX_TASKS_PER_WINDOW", 0, 0, 100_000),
        daily_budget_usd=r.number("LLM_DAILY_BUDGET_USD", 15, 0, 100_000),
        monthly_budget_usd=r.number("LLM_MONTHLY_BUDGET_USD", 150, 0, 1_000_000),
    )


def _pipeline(r: EnvReader) -> PipelineConfig:
    default_categories = ",".join(CATEGORIES[:3])
    return PipelineConfig(
        main_run_cron=r.cron("MAIN_RUN_CRON", "0 0 * * *"),
        egp_run_cron=r.cron("EGP_RUN_CRON", "") if r.text("EGP_RUN_CRON") else "",
        deadline_board_cutoff=r.clock("DEADLINE_BOARD_CUTOFF", time(6, 30)),
        review_window_days=r.integer("REVIEW_WINDOW_DAYS", 14, 1, 365),
        bid_capacity_points_per_week=r.optional_integer(
            "BID_CAPACITY_POINTS_PER_WEEK", 1, 10_000
        ),
        entity_site_max_pages=r.integer("ENTITY_SITE_MAX_PAGES", 30, 1, 500),
        entity_site_recheck_days=r.integer("ENTITY_SITE_RECHECK_DAYS", 7, 1, 365),
        first_night_mode=r.boolean("FIRST_NIGHT_MODE", False),
        first_night_email_min_score=r.integer(
            "FIRST_NIGHT_EMAIL_MIN_SCORE", 70, 0, 100
        ),
        training_start_date=r.iso_date("TRAINING_START_DATE", date(2025, 7, 1)),
        tender_categories=r.subset("TENDER_CATEGORIES", CATEGORIES, default_categories),
    )


def _storage(r: EnvReader) -> StorageConfig:
    return StorageConfig(
        endpoint=r.text("S3_ENDPOINT"),
        bucket=r.text("S3_BUCKET"),
        access_key=r.secret("S3_ACCESS_KEY"),
        secret_key=r.secret("S3_SECRET_KEY"),
    )


def _github(r: EnvReader) -> GithubConfig:
    return GithubConfig(
        enabled=r.boolean("GITHUB_ENABLED", False),
        app_id=r.text("GITHUB_APP_ID"),
        private_key=r.secret("GITHUB_APP_PRIVATE_KEY"),
        installation_id=r.text("GITHUB_INSTALLATION_ID"),
    )


def _services(r: EnvReader) -> ServicesConfig:
    return ServicesConfig(
        search_api_key=r.secret("SEARCH_API_KEY"),
        data_encryption_key=r.secret("DATA_ENCRYPTION_KEY"),
        sentry_dsn=r.secret("SENTRY_DSN"),
        sso_issuer=r.text("SSO_ISSUER"),
        sso_client_id=r.text("SSO_CLIENT_ID"),
        sso_client_secret=r.secret("SSO_CLIENT_SECRET"),
    )


def _safety(r: EnvReader) -> SafetyConfig:
    return SafetyConfig(
        parser_socket=r.text(f"{P}PARSER_SOCKET"),
        clamd_address=r.text(f"{P}CLAMD_ADDRESS"),
    )


def load_env_settings(environ: Mapping[str, str]) -> EnvSettings:
    """Build the EnvSettings or raise ConfigError naming every problem."""
    r = EnvReader(environ)
    app_env = r.choice("APP_ENV", ENVIRONMENTS, None)
    settings = EnvSettings(
        app_env=app_env,
        tz=r.timezone("TZ", "Africa/Nairobi"),
        database_url=r.required_secret("DATABASE_URL"),
        redis_url=r.secret("REDIS_URL"),
        web=_web(r, app_env in DEPLOYED_ENVIRONMENTS),
        storage=_storage(r),
        crawl=_crawl(r),
        llm=_llm(r),
        embeddings=EmbeddingConfig(
            model=r.text("EMBEDDING_MODEL", "BAAI/bge-m3"),
            dim=r.integer("EMBEDDING_DIM", 1024, 1, 16_384),
        ),
        github=_github(r),
        notify=read_notify(r),
        pipeline=_pipeline(r),
        services=_services(r),
        safety=_safety(r),
    )
    check_rules(r, settings)
    if r.problems:
        raise ConfigError(r.problems)
    return settings
