"""FastAPI HTTP service exposing customer cohort retention endpoints."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator

from src.customer_cohort import __version__
from src.customer_cohort.cohort import (
    CohortAnalysisResult,
    clean_transactions,
    compute_cohort_matrix,
    run_cohort_pipeline,
    summarize_retention_insights,
)
from src.customer_cohort.config import Settings, configure_logging, load_settings
from src.customer_cohort.reporting import build_json_report

logger = logging.getLogger(__name__)


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str
    service: str
    version: str


class TransactionRecord(BaseModel):
    """Single customer transaction payload accepted by ``POST /analyze``."""

    InvoiceDate: str = Field(..., min_length=1, max_length=64)
    CustomerID: str | int
    Quantity: float
    UnitPrice: float
    InvoiceNo: str | None = None
    StockCode: str | None = None
    Description: str | None = None
    Country: str | None = None


class AnalyzeRequest(BaseModel):
    """Request payload for running cohort retention analysis."""

    transactions: list[TransactionRecord] | None = Field(
        default=None,
        min_length=1,
        max_length=50_000,
    )
    csv_path: str | None = Field(default=None, min_length=1, max_length=260)
    seed: int = Field(default=42, ge=0, le=2_147_483_647)

    @model_validator(mode="after")
    def validate_exclusive_input(self) -> AnalyzeRequest:
        """Disallow providing both inline transactions and a CSV file path."""
        if self.transactions is not None and self.csv_path is not None:
            raise ValueError("Provide either 'transactions' or 'csv_path', not both")
        return self


class CohortAnalysisResponse(BaseModel):
    """Structured cohort counts, retention rates, and executive insights."""

    summary: dict[str, int]
    insights: dict[str, Any]
    cohort_counts: dict[str, dict[str, int | float | None]]
    retention_rates: dict[str, dict[str, int | float | None]]
    retention_annotations: dict[str, dict[str, str]]


def _resolve_safe_csv_path(raw_path: str, workspace_root: Path) -> Path:
    """Resolve a user-supplied CSV path safely within the configured workspace root."""
    if "\x00" in raw_path:
        raise HTTPException(status_code=400, detail="Invalid characters in csv_path")

    base_dir = workspace_root.resolve()
    candidate = Path(raw_path)
    resolved = (
        candidate.resolve()
        if candidate.is_absolute()
        else (base_dir / candidate).resolve()
    )

    if not resolved.is_relative_to(base_dir):
        raise HTTPException(
            status_code=400,
            detail="csv_path must remain inside the workspace root",
        )
    if resolved.suffix.lower() != ".csv":
        raise HTTPException(
            status_code=400, detail="csv_path must point to a .csv file"
        )
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail="Requested CSV file does not exist")
    return resolved


def _analyze_inline_records(records: list[TransactionRecord]) -> CohortAnalysisResult:
    """Run cohort ETL and matrix computation on validated inline API records."""
    df = pd.DataFrame([record.model_dump() for record in records])
    cleaned_df, dropped_count = clean_transactions(df)
    if cleaned_df.empty:
        raise HTTPException(
            status_code=400,
            detail="No valid transactions remain after filtering invalid rows",
        )
    cohort_counts, retention_matrix = compute_cohort_matrix(cleaned_df)
    insights = summarize_retention_insights(cohort_counts, retention_matrix)
    return CohortAnalysisResult(
        raw_row_count=len(df),
        clean_row_count=len(cleaned_df),
        dropped_row_count=dropped_count,
        cohort_counts=cohort_counts,
        retention_matrix=retention_matrix,
        insights=insights,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance.

    Args:
        settings: Optional injected configuration (primarily for testing).

    Returns:
        Configured :class:`fastapi.FastAPI` application.
    """
    active_settings = settings or load_settings()
    configure_logging(active_settings.log_level)

    application = FastAPI(
        title="Customer Cohort Retention API",
        description="Offline-capable transaction ETL and cohort retention analysis service.",
        version=__version__,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(active_settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.exception(
            "Unhandled error for request path=%s: %s", request.url.path, exc
        )
        return JSONResponse(
            status_code=500, content={"detail": "Internal server error"}
        )

    @application.get("/health", response_model=HealthResponse, tags=["System"])
    async def health() -> HealthResponse:
        logger.info("Health probe served")
        return HealthResponse(
            status="ok",
            service="customer-cohort-analysis",
            version=__version__,
        )

    @application.get(
        "/cohort/retention",
        response_model=CohortAnalysisResponse,
        tags=["Cohort Analysis"],
    )
    async def default_retention() -> dict[str, Any]:
        default_csv = (
            active_settings.workspace_root / active_settings.data_path
        ).resolve()
        csv_input: Path | None = (
            default_csv
            if default_csv.is_relative_to(active_settings.workspace_root.resolve())
            and default_csv.is_file()
            else None
        )
        result = run_cohort_pipeline(
            csv_path=csv_input,
            seed=active_settings.random_seed,
            n_rows=active_settings.synthetic_rows,
            n_customers=active_settings.synthetic_customers,
            max_rows=active_settings.max_csv_rows,
        )
        return build_json_report(result)

    @application.post(
        "/analyze",
        response_model=CohortAnalysisResponse,
        tags=["Cohort Analysis"],
    )
    async def analyze(payload: AnalyzeRequest) -> dict[str, Any]:
        if payload.transactions is not None:
            result = _analyze_inline_records(payload.transactions)
            return build_json_report(result)

        if payload.csv_path is not None:
            safe_path = _resolve_safe_csv_path(
                payload.csv_path,
                active_settings.workspace_root,
            )
            try:
                result = run_cohort_pipeline(
                    csv_path=safe_path,
                    max_rows=active_settings.max_csv_rows,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            return build_json_report(result)

        result = run_cohort_pipeline(
            csv_path=None,
            seed=payload.seed,
            n_rows=active_settings.synthetic_rows,
            n_customers=active_settings.synthetic_customers,
        )
        return build_json_report(result)

    return application


app = create_app()
