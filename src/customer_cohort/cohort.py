"""Core ETL, deterministic synthetic generation, and cohort retention math."""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS: tuple[str, ...] = (
    "InvoiceDate",
    "CustomerID",
    "Quantity",
    "UnitPrice",
)
DEFAULT_START_DATE = datetime(2023, 1, 1)
DAYS_IN_YEAR = 365


@dataclass(frozen=True)
class CohortAnalysisResult:
    """Container for cleaned transaction counts, retention matrices, and insights."""

    raw_row_count: int
    clean_row_count: int
    dropped_row_count: int
    cohort_counts: pd.DataFrame
    retention_matrix: pd.DataFrame
    insights: dict[str, Any]


def generate_synthetic_transactions(
    n_rows: int = 1000,
    n_customers: int = 200,
    seed: int = 42,
    start_date: datetime = DEFAULT_START_DATE,
) -> pd.DataFrame:
    """Generate deterministic offline synthetic e-commerce transactions.

    Args:
        n_rows: Number of transaction rows to synthesize.
        n_customers: Pool size of distinct customer IDs.
        seed: Random seed controlling both NumPy and stdlib RNGs.
        start_date: Inclusive start timestamp for generated invoices.

    Returns:
        DataFrame matching the canonical transaction schema.

    Raises:
        ValueError: If row count, customer pool size, or seed is invalid.
    """
    if n_rows <= 0:
        raise ValueError(f"n_rows must be positive, got {n_rows}")
    if n_customers <= 0:
        raise ValueError(f"n_customers must be positive, got {n_customers}")
    if seed < 0:
        raise ValueError(f"seed must be non-negative, got {seed}")

    rng = np.random.default_rng(seed)
    py_rng = random.Random(seed)

    customer_ids = rng.integers(10000, 19999, size=n_customers).tolist()
    day_offsets = rng.integers(0, DAYS_IN_YEAR, size=n_rows).tolist()
    hour_offsets = rng.integers(0, 23, size=n_rows).tolist()
    minute_offsets = rng.integers(0, 59, size=n_rows).tolist()

    dates = [
        (
            start_date + timedelta(days=int(day), hours=int(hour), minutes=int(minute))
        ).strftime("%m/%d/%Y %H:%M")
        for day, hour, minute in zip(
            day_offsets, hour_offsets, minute_offsets, strict=True
        )
    ]

    df = pd.DataFrame(
        {
            "InvoiceNo": [
                str(val) for val in rng.integers(500000, 600000, size=n_rows)
            ],
            "StockCode": [str(val) for val in rng.integers(10000, 99999, size=n_rows)],
            "Description": [
                f"Product {val}" for val in rng.integers(1, 20, size=n_rows)
            ],
            "Quantity": rng.integers(1, 20, size=n_rows),
            "InvoiceDate": dates,
            "UnitPrice": np.round(rng.uniform(1.0, 100.0, size=n_rows), 2),
            "CustomerID": [py_rng.choice(customer_ids) for _ in range(n_rows)],
            "Country": ["Indonesia"] * n_rows,
        }
    )
    logger.info(
        "Generated %d synthetic transactions across %d customer pool (seed=%d)",
        len(df),
        n_customers,
        seed,
    )
    return df


def _validate_required_columns(df: pd.DataFrame) -> None:
    """Validate that all required transaction columns are present."""
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required transaction columns: {', '.join(missing)}")


def load_transactions_csv(
    csv_path: str | Path, max_rows: int | None = None
) -> pd.DataFrame:
    """Load and validate a transaction CSV file with encoding fallback.

    Args:
        csv_path: Path to the input CSV file.
        max_rows: Optional upper bound on rows loaded from disk.

    Returns:
        Loaded transaction DataFrame.

    Raises:
        FileNotFoundError: If ``csv_path`` does not exist.
        ValueError: If file extension, row bound, or required schema is invalid.
    """
    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError(f"Transaction CSV file not found: {path}")
    if path.suffix.lower() != ".csv":
        raise ValueError(f"Expected a .csv file, got {path.suffix!r}")
    if max_rows is not None and max_rows <= 0:
        raise ValueError(f"max_rows must be positive when provided, got {max_rows}")

    try:
        df = pd.read_csv(path, encoding="utf-8", nrows=max_rows)
    except UnicodeDecodeError:
        logger.warning("UTF-8 decode failed for %s; falling back to ISO-8859-1", path)
        df = pd.read_csv(path, encoding="ISO-8859-1", nrows=max_rows)

    _validate_required_columns(df)
    logger.info("Loaded %d rows from CSV %s", len(df), path)
    return df


def clean_transactions(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Coerce types, drop invalid dates/IDs, and filter non-positive sales lines.

    Args:
        df: Raw transaction DataFrame containing required schema columns.

    Returns:
        Tuple of ``(cleaned_dataframe, dropped_row_count)``.

    Raises:
        ValueError: If required columns are missing.
    """
    _validate_required_columns(df)
    if df.empty:
        logger.warning("Received empty transaction DataFrame for cleaning")
        return df.copy(), 0

    raw_count = len(df)
    working = df.copy()
    working["InvoiceDate"] = pd.to_datetime(working["InvoiceDate"], errors="coerce")
    working["Quantity"] = pd.to_numeric(working["Quantity"], errors="coerce")
    working["UnitPrice"] = pd.to_numeric(working["UnitPrice"], errors="coerce")

    valid_mask = (
        working["InvoiceDate"].notna()
        & working["CustomerID"].notna()
        & (working["Quantity"] > 0)
        & (working["UnitPrice"] > 0)
    )
    cleaned = working.loc[valid_mask].copy()
    if cleaned["CustomerID"].dtype == object:
        cleaned["CustomerID"] = cleaned["CustomerID"].astype(str).str.strip()
        cleaned = cleaned[cleaned["CustomerID"] != ""].copy()

    cleaned["year"] = cleaned["InvoiceDate"].dt.year.astype(int)
    cleaned["month"] = cleaned["InvoiceDate"].dt.month.astype(int)
    cleaned["cohort"] = (cleaned["year"] * 100 + cleaned["month"]).astype(int)

    dropped_count = raw_count - len(cleaned)
    if dropped_count > 0:
        logger.warning(
            "Filtered %d invalid transaction rows out of %d", dropped_count, raw_count
        )
    else:
        logger.info(
            "Cleaned %d valid transactions with zero dropped rows", len(cleaned)
        )
    return cleaned, dropped_count


def compute_cohort_matrix(
    cleaned_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute monthly active customer counts and retention rates by cohort index.

    Args:
        cleaned_df: Cleaned transaction DataFrame from :func:`clean_transactions`.

    Returns:
        Tuple of ``(cohort_counts, retention_matrix)`` DataFrames indexed by
        ``first_cohort`` (``YYYYMM``) with integer ``cohort_distance`` columns.

    Raises:
        ValueError: If ``cleaned_df`` is empty or missing required columns.
    """
    if cleaned_df.empty:
        raise ValueError("Cannot compute cohort matrix from empty cleaned transactions")

    working = cleaned_df.copy()
    if "year" not in working.columns or "month" not in working.columns:
        working["InvoiceDate"] = pd.to_datetime(working["InvoiceDate"], errors="coerce")
        working = working.dropna(subset=["InvoiceDate", "CustomerID"]).copy()
        if working.empty:
            raise ValueError(
                "No valid InvoiceDate/CustomerID records remain for cohort matrix"
            )
        working["year"] = working["InvoiceDate"].dt.year.astype(int)
        working["month"] = working["InvoiceDate"].dt.month.astype(int)

    working["cohort"] = (working["year"] * 100 + working["month"]).astype(int)
    working["first_cohort"] = (
        working.groupby("CustomerID")["cohort"].transform("min").astype(int)
    )
    cohort_year = working["first_cohort"] // 100
    cohort_month = working["first_cohort"] % 100
    working["cohort_distance"] = (
        (working["year"] - cohort_year) * 12 + (working["month"] - cohort_month)
    ).astype(int)

    cohort_counts = pd.pivot_table(
        working,
        index="first_cohort",
        columns="cohort_distance",
        values="CustomerID",
        aggfunc=pd.Series.nunique,
    )
    cohort_counts = cohort_counts.sort_index(axis=0).sort_index(axis=1)

    cohort_sizes = cohort_counts.iloc[:, 0]
    if (cohort_sizes <= 0).any() or cohort_sizes.isna().any():
        raise ValueError(
            "Invalid Month-0 cohort size detected during retention calculation"
        )

    retention_matrix = cohort_counts.divide(cohort_sizes, axis=0)
    logger.info(
        "Computed cohort matrix shape=%s across %d cohorts",
        cohort_counts.shape,
        cohort_counts.shape[0],
    )
    return cohort_counts, retention_matrix


def summarize_retention_insights(
    cohort_counts: pd.DataFrame,
    retention_matrix: pd.DataFrame,
) -> dict[str, Any]:
    """Extract executive summary metrics from cohort counts and retention rates.

    Args:
        cohort_counts: Unique customer counts per cohort and month offset.
        retention_matrix: Normalized retention rates in ``[0.0, 1.0]``.

    Returns:
        Dictionary of cohort acquisition, Month-1 dropoff, and golden cohort metrics.

    Raises:
        ValueError: If matrices are empty or misaligned.
    """
    if cohort_counts.empty or retention_matrix.empty:
        raise ValueError("Cannot summarize empty cohort matrices")

    month_zero_col = cohort_counts.columns[0]
    cohort_sizes = {
        str(int(idx)): int(val) for idx, val in cohort_counts[month_zero_col].items()
    }
    total_acquired = int(sum(cohort_sizes.values()))

    avg_month_1_retention: float | None = None
    avg_month_1_dropoff: float | None = None
    if 1 in retention_matrix.columns:
        month_1_series = retention_matrix[1].dropna()
        if not month_1_series.empty:
            avg_month_1_retention = round(float(month_1_series.mean()), 4)
            avg_month_1_dropoff = round(1.0 - avg_month_1_retention, 4)

    golden_cohort: str | None = None
    golden_retention: float | None = None
    post_zero_cols = [col for col in retention_matrix.columns if int(col) >= 1]
    if post_zero_cols:
        mean_post_zero = (
            retention_matrix[post_zero_cols].mean(axis=1, skipna=True).dropna()
        )
        if not mean_post_zero.empty:
            best_idx = mean_post_zero.idxmax()
            golden_cohort = str(int(best_idx))
            golden_retention = round(float(mean_post_zero.loc[best_idx]), 4)

    insights = {
        "total_cohorts": int(retention_matrix.shape[0]),
        "max_cohort_distance": int(max(int(c) for c in retention_matrix.columns)),
        "total_acquired_customers": total_acquired,
        "avg_month_1_retention": avg_month_1_retention,
        "avg_month_1_dropoff": avg_month_1_dropoff,
        "golden_cohort": golden_cohort,
        "golden_cohort_avg_retention": golden_retention,
        "cohort_sizes": cohort_sizes,
    }
    logger.info(
        "Summarized insights: cohorts=%d acquired=%d golden=%s",
        insights["total_cohorts"],
        total_acquired,
        golden_cohort,
    )
    return insights


def run_cohort_pipeline(
    csv_path: str | Path | None = None,
    *,
    seed: int = 42,
    n_rows: int = 1000,
    n_customers: int = 200,
    max_rows: int | None = None,
) -> CohortAnalysisResult:
    """Execute end-to-end cohort analysis pipeline from CSV or synthetic data.

    Args:
        csv_path: Optional CSV dataset path. Uses deterministic synthetic data if None.
        seed: Random seed when generating synthetic fallback transactions.
        n_rows: Synthetic transaction count when ``csv_path`` is None.
        n_customers: Synthetic customer pool size when ``csv_path`` is None.
        max_rows: Optional max rows to read when loading a CSV file.

    Returns:
        Completed :class:`CohortAnalysisResult`.
    """
    if csv_path is not None:
        raw_df = load_transactions_csv(csv_path, max_rows=max_rows)
    else:
        raw_df = generate_synthetic_transactions(
            n_rows=n_rows,
            n_customers=n_customers,
            seed=seed,
        )

    cleaned_df, dropped_count = clean_transactions(raw_df)
    cohort_counts, retention_matrix = compute_cohort_matrix(cleaned_df)
    insights = summarize_retention_insights(cohort_counts, retention_matrix)

    return CohortAnalysisResult(
        raw_row_count=len(raw_df),
        clean_row_count=len(cleaned_df),
        dropped_row_count=dropped_count,
        cohort_counts=cohort_counts,
        retention_matrix=retention_matrix,
        insights=insights,
    )
