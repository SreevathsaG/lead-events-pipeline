"""
config/settings.py
------------------
Centralised configuration loader.
All secrets are read from environment variables (via .env file in development).
No secrets are hardcoded.
"""

import os
import logging
from dataclasses import dataclass

from dotenv import load_dotenv

# Load .env file if it exists (dev/test convenience)
load_dotenv()


@dataclass(frozen=True)
class SnowflakeConfig:
    """Immutable Snowflake connection settings."""
    account: str
    user: str
    password: str
    warehouse: str
    database: str
    schema: str
    role: str


@dataclass(frozen=True)
class AppConfig:
    """Immutable application-level settings."""
    snowflake: SnowflakeConfig
    source_table: str
    target_table: str
    log_level: str


def _require_env(key: str) -> str:
    """Read a required environment variable; raise clearly if missing."""
    value = os.getenv(key)
    if not value:
        raise EnvironmentError(
            f"Required environment variable '{key}' is not set. "
            f"Check your .env file or deployment configuration."
        )
    return value


def load_config() -> AppConfig:
    """
    Build and return the application configuration from environment variables.
    Raises EnvironmentError if any required variable is missing.
    """
    snowflake_cfg = SnowflakeConfig(
        account=_require_env("SNOWFLAKE_ACCOUNT"),
        user=_require_env("SNOWFLAKE_USER"),
        password=_require_env("SNOWFLAKE_PASSWORD"),
        warehouse=_require_env("SNOWFLAKE_WAREHOUSE"),
        database=_require_env("SNOWFLAKE_DATABASE"),
        schema=_require_env("SNOWFLAKE_SCHEMA"),
        role=os.getenv("SNOWFLAKE_ROLE", "SYSADMIN"),
    )

    return AppConfig(
        snowflake=snowflake_cfg,
        source_table=os.getenv("SOURCE_TABLE", "LEADS"),
        target_table=os.getenv("TARGET_TABLE", "LEAD_EVENTS"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
    )
