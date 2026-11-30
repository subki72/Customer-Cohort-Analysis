"""CLI entrypoint for offline Customer Cohort Analysis and FastAPI serving."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

import uvicorn

from src.customer_cohort import __version__
from src.customer_cohort.cohort import run_cohort_pipeline
from src.customer_cohort.config import Settings, configure_logging, load_settings
from src.customer_cohort.reporting import (
    build_json_report,
    save_json_report,
    save_markdown_report,
    save_retention_heatmap,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Customer Cohort Retention Analysis CLI & API server",
    )
    parser.add_argument(
        "--health",
        action="store_true",
        help="Emit JSON health status and exit",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run offline demo cohort pipeline using dummy_data.csv or synthetic fallback",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="Analyze a specific transaction CSV file",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory to write cohort_heatmap.png, cohort_report.json, and cohort_report.md",
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="Print JSON summary to stdout without writing output files",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed override for synthetic transaction generation",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the FastAPI HTTP service with uvicorn",
    )
    parser.add_argument("--host", type=str, default=None, help="Bind host for --serve")
    parser.add_argument("--port", type=int, default=None, help="Bind port for --serve")
    return parser


def _write_stdout_json(payload: dict[str, object]) -> None:
    """Write formatted JSON payload to stdout cleanly."""
    sys.stdout.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")


def _execute_analysis(
    settings: Settings,
    csv_path: Path | None,
    output_dir: Path,
    *,
    save_artifacts: bool,
    seed: int,
) -> int:
    """Run cohort analysis pipeline and optionally persist reports and heatmap."""
    result = run_cohort_pipeline(
        csv_path=csv_path,
        seed=seed,
        n_rows=settings.synthetic_rows,
        n_customers=settings.synthetic_customers,
        max_rows=settings.max_csv_rows,
    )
    report = build_json_report(result)

    if save_artifacts:
        output_dir.mkdir(parents=True, exist_ok=True)
        heatmap_path = save_retention_heatmap(
            result.retention_matrix,
            output_dir / "cohort_heatmap.png",
        )
        json_path = save_json_report(result, output_dir / "cohort_report.json")
        md_path = save_markdown_report(result, output_dir / "cohort_report.md")
        logger.info(
            "Generated artifacts: heatmap=%s json=%s markdown=%s",
            heatmap_path,
            json_path,
            md_path,
        )

    _write_stdout_json(
        {
            "summary": report["summary"],
            "insights": report["insights"],
            "artifacts_saved": save_artifacts,
            "output_dir": str(output_dir) if save_artifacts else None,
        }
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run CLI command dispatch and return process exit code."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    settings = load_settings()
    configure_logging(settings.log_level)

    if args.health:
        default_csv = settings.workspace_root / settings.data_path
        _write_stdout_json(
            {
                "status": "ok",
                "service": "customer-cohort-analysis",
                "version": __version__,
                "data_file_present": default_csv.is_file(),
            }
        )
        return 0

    if args.serve:
        host = args.host or settings.api_host
        port = args.port or settings.api_port
        logger.info("Starting uvicorn server on %s:%d", host, port)
        uvicorn.run("src.customer_cohort.api:app", host=host, port=port, reload=False)
        return 0

    target_output_dir = args.output_dir or settings.output_dir
    seed = args.seed if args.seed is not None else settings.random_seed

    if args.csv is not None:
        return _execute_analysis(
            settings,
            args.csv,
            target_output_dir,
            save_artifacts=not args.no_save,
            seed=seed,
        )

    if args.demo:
        bundled_csv = settings.workspace_root / settings.data_path
        csv_input = bundled_csv if bundled_csv.is_file() else None
        logger.info("Running demo mode (source=%s)", csv_input or "synthetic")
        return _execute_analysis(
            settings,
            csv_input,
            target_output_dir,
            save_artifacts=not args.no_save,
            seed=seed,
        )

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
