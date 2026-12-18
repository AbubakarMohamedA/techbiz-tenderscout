"""The frozen settings objects the bot reads after start-up (blueprint Appendix B).

common.env.load_env_settings() builds and checks them; Django exposes the result as
settings.TENDERSCOUT_ENV. Secret fields are excluded from repr(), so a settings dump or error
report never prints them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, time

DEPLOYED_ENVIRONMENTS = ("staging", "production")


@dataclass(frozen=True)
class WebConfig:
    """Django and HTTP settings (TENDERSCOUT_* variables)."""

    secret_key: str = field(repr=False)
    allowed_hosts: tuple[str, ...]
    tls_mode: str  # off (dev only), service (Gunicorn terminates TLS), proxy (Caddy)
    num_proxies: int
    log_level: str
    ip_per_min: int
    user_per_min: int
    db_conn_max_age: int


@dataclass(frozen=True)
class StorageConfig:
    endpoint: str
    bucket: str
    access_key: str = field(repr=False)
    secret_key: str = field(repr=False)


@dataclass(frozen=True)
class CrawlConfig:
    headless: bool
    min_delay_s: float
    max_delay_s: float
    user_agent_suffix: str
    # The e-GP adapter's off switch (blueprint 3.6, Appendix B); honoured by FR-011.
    egp_enabled: bool


@dataclass(frozen=True)
class LlmConfig:
    auth_mode: str  # subscription | api_key
    production_mode: str  # full | light | off
    oauth_token: str = field(repr=False)
    api_key: str = field(repr=False)
    model_classify: str
    model_extract: str
    model_draft: str
    model_qa: str
    max_input_tokens: int
    limit_retry_minutes: int
    min_seconds_between_tasks: float
    max_tasks_per_window: int  # 0 = no cap
    daily_budget_usd: float
    monthly_budget_usd: float


@dataclass(frozen=True)
class EmbeddingConfig:
    model: str
    dim: int


@dataclass(frozen=True)
class GithubConfig:
    enabled: bool
    app_id: str
    private_key: str = field(repr=False)
    installation_id: str


@dataclass(frozen=True)
class TelegramConfig:
    bot_token: str = field(repr=False)
    webhook_secret: str = field(repr=False)
    owner_user_id: int | None
    fallback_group_id: int | None


@dataclass(frozen=True)
class EmailConfig:
    host: str
    port: int
    user: str
    password: str = field(repr=False)
    sender: str  # SMTP_FROM
    alert_emails: tuple[str, ...]
    max_mb: int


@dataclass(frozen=True)
class WhatsAppConfig:
    phone_number_id: str
    business_account_id: str
    access_token: str = field(repr=False)
    app_secret: str = field(repr=False)
    verify_token: str = field(repr=False)


@dataclass(frozen=True)
class NotifyConfig:
    channels: tuple[str, ...]
    telegram: TelegramConfig
    email: EmailConfig
    whatsapp: WhatsAppConfig


@dataclass(frozen=True)
class PipelineConfig:
    main_run_cron: str
    egp_run_cron: str  # empty: e-GP is read in the main run
    deadline_board_cutoff: time
    review_window_days: int
    bid_capacity_points_per_week: int | None
    entity_site_max_pages: int
    entity_site_recheck_days: int
    first_night_mode: bool
    first_night_email_min_score: int
    training_start_date: date
    tender_categories: tuple[str, ...]


@dataclass(frozen=True)
class ServicesConfig:
    """Optional services and keys used by later features."""

    search_api_key: str = field(repr=False)
    data_encryption_key: str = field(repr=False)
    sentry_dsn: str = field(repr=False)
    sso_issuer: str
    sso_client_id: str
    sso_client_secret: str = field(repr=False)


@dataclass(frozen=True)
class SafetyConfig:
    """Where untrusted files are scanned and parsed (§16, ADR 0052)."""

    parser_socket: str  # of the parser container; empty (dev only): a local process
    clamd_address: str  # host:port or a socket's path; empty: no scanner


@dataclass(frozen=True)
class EnvSettings:
    app_env: str  # dev | staging | production
    tz: str
    database_url: str = field(repr=False)
    redis_url: str = field(repr=False)
    web: WebConfig
    storage: StorageConfig
    crawl: CrawlConfig
    llm: LlmConfig
    embeddings: EmbeddingConfig
    github: GithubConfig
    notify: NotifyConfig
    pipeline: PipelineConfig
    services: ServicesConfig
    safety: SafetyConfig

    @property
    def deployed(self) -> bool:
        """True on staging and production (the shared servers)."""
        return self.app_env in DEPLOYED_ENVIRONMENTS
