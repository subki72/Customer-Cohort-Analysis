"""Customer Cohort Analysis package for deterministic ETL, retention matrices, and reporting."""

from __future__ import annotations

from src.customer_cohort.cohort import (
    CohortAnalysisResult,
    clean_transactions,
    compute_cohort_matrix,
    generate_synthetic_transactions,
    load_transactions_csv,
    run_cohort_pipeline,
    summarize_retention_insights,
)
from src.customer_cohort.config import Settings, configure_logging, load_settings
from src.customer_cohort.reporting import (
    build_json_report,
    build_markdown_report,
    format_retention_annotations,
    save_json_report,
    save_markdown_report,
    save_retention_heatmap,
)

__version__ = "1.0.0"

__all__ = [
    "CohortAnalysisResult",
    "Settings",
    "__version__",
    "build_json_report",
    "build_markdown_report",
    "clean_transactions",
    "compute_cohort_matrix",
    "configure_logging",
    "format_retention_annotations",
    "generate_synthetic_transactions",
    "load_settings",
    "load_transactions_csv",
    "run_cohort_pipeline",
    "save_json_report",
    "save_markdown_report",
    "save_retention_heatmap",
    "summarize_retention_insights",
]
