"""Application configuration and structured logging utilities."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

DEFAULT_WORKSPACE_ROOT: Path = Path(__file__).resolve().parents[2]
ALLOWED_DATA_EXTENSIONS: frozenset[str] = frozenset({".csv"})
VALID_LOG_LEVELS: frozenset[str] = frozenset(
    {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
)


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings loaded from environment variables."""

    environment: str = "development"
    log_level: str = "INFO"
    data_path: Path = Path("dummy_data.csv")
    output_dir: Path = Path("outputs")
    synthetic_rows: int = 1000
    synthetic_customers: int = 200
    random_seed: int = 42
    max_csv_rows: int = 250_000
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: tuple[str, ...] = ("http://localhost:3000", "http://localhost:8000")
    workspace_root: Path = DEFAULT_WORKSPACE_ROOT


def _parse_positive_int(raw_value: str | None, default: int, field_name: str) -> int:
    """Parse a strictly positive integer from an environment value."""
    if raw_value is None or not raw_value.strip():
        return default
    try:
        parsed = int(raw_value.strip())
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an integer, got {raw_value!r}") from exc
    if parsed <= 0:
        raise ValueError(f"{field_name} must be positive, got {parsed}")
    return parsed


def _parse_non_negative_int(
    raw_value: str | None, default: int, field_name: str
) -> int:
    """Parse a non-negative integer from an environment value."""
    if raw_value is None or not raw_value.strip():
        return default
    try:
        parsed = int(raw_value.strip())
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an integer, got {raw_value!r}") from exc
    if parsed < 0:
        raise ValueError(f"{field_name} must be non-negative, got {parsed}")
    return parsed


def _parse_cors_origins(raw_origins: str | None) -> tuple[str, ...]:
    """Parse comma-separated CORS origins into a normalized tuple."""
    if not raw_origins or not raw_origins.strip():
        return ("http://localhost:3000", "http://localhost:8000")
    origins = tuple(item.strip() for item in raw_origins.split(",") if item.strip())
    return origins or ("http://localhost:3000",)


def load_settings(env_file: str | Path | None = None) -> Settings:
    """Load configuration from optional dotenv file and environment variables.

    Args:
        env_file: Optional path to a `.env` file. When provided, overrides unset vars.

    Returns:
        Validated immutable `Settings` instance.

    Raises:
        ValueError: If numeric settings or log level values are invalid.
    """
    if env_file is not None:
        load_dotenv(dotenv_path=Path(env_file), override=False)
    else:
        load_dotenv(override=False)

    log_level = os.getenv("COHORT_LOG_LEVEL", "INFO").strip().upper()
    if log_level not in VALID_LOG_LEVELS:
        raise ValueError(f"Unsupported COHORT_LOG_LEVEL: {log_level!r}")

    settings = Settings(
        environment=os.getenv("COHORT_ENV", "development").strip() or "development",
        log_level=log_level,
        data_path=Path(
            os.getenv("COHORT_DATA_PATH", "dummy_data.csv").strip() or "dummy_data.csv"
        ),
        output_dir=Path(os.getenv("COHORT_OUTPUT_DIR", "outputs").strip() or "outputs"),
        synthetic_rows=_parse_positive_int(
            os.getenv("COHORT_SYNTHETIC_ROWS"), 1000, "COHORT_SYNTHETIC_ROWS"
        ),
        synthetic_customers=_parse_positive_int(
            os.getenv("COHORT_SYNTHETIC_CUSTOMERS"), 200, "COHORT_SYNTHETIC_CUSTOMERS"
        ),
        random_seed=_parse_non_negative_int(
            os.getenv("COHORT_RANDOM_SEED"), 42, "COHORT_RANDOM_SEED"
        ),
        max_csv_rows=_parse_positive_int(
            os.getenv("COHORT_MAX_CSV_ROWS"), 250_000, "COHORT_MAX_CSV_ROWS"
        ),
        api_host=os.getenv("COHORT_API_HOST", "0.0.0.0").strip() or "0.0.0.0",
        api_port=_parse_positive_int(
            os.getenv("COHORT_API_PORT"), 8000, "COHORT_API_PORT"
        ),
        cors_origins=_parse_cors_origins(os.getenv("COHORT_CORS_ORIGINS")),
    )
    logger.info(
        "Loaded settings for env=%s data_path=%s output_dir=%s",
        settings.environment,
        settings.data_path,
        settings.output_dir,
    )
    return settings


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure structured leveled logging for the package.

    Args:
        level: Logging level name (e.g., ``INFO``, ``DEBUG``).

    Returns:
        Configured package logger instance.
    """
    normalized = level.strip().upper()
    if normalized not in VALID_LOG_LEVELS:
        raise ValueError(f"Invalid log level: {level!r}")

    numeric_level = getattr(logging, normalized)
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=numeric_level,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        )
    else:
        root_logger.setLevel(numeric_level)

    pkg_logger = logging.getLogger("src.customer_cohort")
    pkg_logger.setLevel(numeric_level)
    logger.info("Configured structured logging at level=%s", normalized)
    return pkg_logger
