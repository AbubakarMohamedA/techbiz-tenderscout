"""
Module name   : common.config_types
Purpose       : The frozen settings objects the service reads after start-up.
Description   : ServiceConfig and its parts (database, IdP, limits) are built and checked by
                common.env.load_service_config() and exposed as settings.SERVICE_CONFIG.
                Secret fields are excluded from repr(), so a settings dump or error report
                never prints them (S3-SEC-27; S3-OPS-04).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 CFG-01      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_env.py (UT-040..UT-055)
Hard-coding approval : none
Security notes: S3-SEC-27, S3-OPS-04
Sample execute: settings.SERVICE_CONFIG.limits.user_per_min

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from dataclasses import dataclass, field

SHARED_ENVIRONMENTS = ("test", "uat", "prod")


@dataclass(frozen=True)
class DatabaseConfig:
    host: str
    port: int
    name: str
    user: str
    password: str = field(repr=False)
    ssl_mode: str
    ssl_root_cert: str
    conn_max_age: int


@dataclass(frozen=True)
class AuthConfig:
    issuer: str
    audience: str
    jwks_url: str
    jwks_file: str
    algorithms: tuple[str, ...]
    token_type: str
    max_token_age_min: int


@dataclass(frozen=True)
class LimitsConfig:
    ip_per_min: int
    client_per_min: int
    user_per_min: int
    page_size_default: int
    page_size_max: int


@dataclass(frozen=True)
class ServiceConfig:
    env: str
    secret_key: str = field(repr=False)
    allowed_hosts: tuple[str, ...]
    source_system: str
    problem_base_url: str
    tls_mode: str
    num_proxies: int
    log_level: str
    data_driver: str
    cache_url: str
    cache_password: str = field(repr=False)
    database: DatabaseConfig
    auth: AuthConfig
    limits: LimitsConfig

    @property
    def shared(self) -> bool:
        """True in test, UAT and production (the environments other people use)."""
        return self.env in SHARED_ENVIRONMENTS
