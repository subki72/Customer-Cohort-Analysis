"""Headless visualization and executive report exporters for cohort analysis."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import seaborn as sns
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from src.customer_cohort.cohort import CohortAnalysisResult

logger = logging.getLogger(__name__)


def format_retention_annotations(retention_matrix: pd.DataFrame) -> pd.DataFrame:
    """Format retention rates as integer percentages while guarding NaN cells.

    Args:
        retention_matrix: Retention ratio DataFrame in ``[0.0, 1.0]``.

    Returns:
        String-typed DataFrame where ``NaN`` entries become empty strings ``""``.
    """
    if retention_matrix.empty:
        return retention_matrix.copy()

    return retention_matrix.map(lambda val: "" if pd.isna(val) else f"{float(val):.0%}")


def save_retention_heatmap(
    retention_matrix: pd.DataFrame,
    output_path: str | Path,
    title: str = "Cohort Analysis - Retention Rate",
    figsize: tuple[int, int] = (14, 10),
) -> Path:
    """Render and persist a headless cohort retention heatmap image.

    Args:
        retention_matrix: Normalized retention DataFrame from cohort computation.
        output_path: Destination image path (e.g., ``outputs/cohort_heatmap.png``).
        title: Chart title displayed above the heatmap.
        figsize: Figure dimensions in inches as ``(width, height)``.

    Returns:
        Resolved :class:`pathlib.Path` to the written image file.

    Raises:
        ValueError: If ``retention_matrix`` is empty.
    """
    if retention_matrix.empty:
        raise ValueError("Cannot render heatmap from an empty retention matrix")

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    annotations = format_retention_annotations(retention_matrix)

    fig = Figure(figsize=figsize)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)

    sns.heatmap(
        retention_matrix,
        annot=annotations,
        fmt="",
        mask=retention_matrix.isnull(),
        ax=ax,
        square=True,
        linewidth=1,
        cmap=sns.cubehelix_palette(8),
        annot_kws={"size": 9, "color": "black"},
    )
    ax.set_title(title)
    ax.set_xlabel("Cohort Distance (Months)")
    ax.set_ylabel("First Purchase Cohort (YYYYMM)")
    ax.tick_params(axis="y", rotation=0)

    fig.savefig(destination, dpi=150, bbox_inches="tight")
    fig.clear()
    logger.info("Saved retention heatmap to %s", destination)
    return destination


def _matrix_to_nested_dict(
    matrix: pd.DataFrame,
    *,
    as_int: bool = False,
    decimals: int = 4,
) -> dict[str, dict[str, int | float | None]]:
    """Convert a DataFrame matrix into JSON-safe nested dictionaries without NaN."""
    serialized: dict[str, dict[str, int | float | None]] = {}
    for row_idx in matrix.index:
        row_key = str(int(row_idx))
        row_payload: dict[str, int | float | None] = {}
        for col_idx in matrix.columns:
            col_key = str(int(col_idx))
            raw_val = matrix.loc[row_idx, col_idx]
            if pd.isna(raw_val):
                row_payload[col_key] = None
            elif as_int:
                row_payload[col_key] = int(raw_val)
            else:
                row_payload[col_key] = round(float(raw_val), decimals)
        serialized[row_key] = row_payload
    return serialized


def _annotations_to_nested_dict(annotations: pd.DataFrame) -> dict[str, dict[str, str]]:
    """Convert formatted string annotation DataFrame into nested dictionaries."""
    return {
        str(int(row_idx)): {
            str(int(col_idx)): str(annotations.loc[row_idx, col_idx])
            for col_idx in annotations.columns
        }
        for row_idx in annotations.index
    }


def build_json_report(result: CohortAnalysisResult) -> dict[str, Any]:
    """Build a strict JSON-serializable report payload from analysis results."""
    annotations = format_retention_annotations(result.retention_matrix)
    return {
        "summary": {
            "raw_row_count": result.raw_row_count,
            "clean_row_count": result.clean_row_count,
            "dropped_row_count": result.dropped_row_count,
        },
        "insights": result.insights,
        "cohort_counts": _matrix_to_nested_dict(result.cohort_counts, as_int=True),
        "retention_rates": _matrix_to_nested_dict(
            result.retention_matrix, as_int=False
        ),
        "retention_annotations": _annotations_to_nested_dict(annotations),
    }


def save_json_report(result: CohortAnalysisResult, output_path: str | Path) -> Path:
    """Write strict JSON cohort report (no NaN literals) to disk."""
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = build_json_report(result)
    with open(destination, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, indent=2, allow_nan=False)
        handle.write("\n")
    logger.info("Saved JSON cohort report to %s", destination)
    return destination


def build_markdown_report(result: CohortAnalysisResult) -> str:
    """Build an executive Markdown cohort retention summary report."""
    insights = result.insights
    annotations = format_retention_annotations(result.retention_matrix)
    month_1_ret = insights.get("avg_month_1_retention")
    month_1_drop = insights.get("avg_month_1_dropoff")
    golden_ret = insights.get("golden_cohort_avg_retention")

    lines = [
        "# Customer Cohort Retention Report",
        "",
        "## Executive Metrics",
        f"- **Raw Transactions**: {result.raw_row_count}",
        f"- **Clean Transactions**: {result.clean_row_count} (dropped: {result.dropped_row_count})",
        f"- **Total Cohorts**: {insights.get('total_cohorts', 0)}",
        f"- **Total Acquired Customers**: {insights.get('total_acquired_customers', 0)}",
        (
            f"- **Average Month-1 Retention**: {month_1_ret:.1%}"
            if month_1_ret is not None
            else "- **Average Month-1 Retention**: N/A"
        ),
        (
            f"- **Average Month-1 Drop-off**: {month_1_drop:.1%}"
            if month_1_drop is not None
            else "- **Average Month-1 Drop-off**: N/A"
        ),
        (
            f"- **Golden Cohort**: {insights.get('golden_cohort')} ({golden_ret:.1%} avg post-M0)"
            if insights.get("golden_cohort") is not None and golden_ret is not None
            else "- **Golden Cohort**: N/A"
        ),
        "",
        "## Retention Percentage Matrix",
        "",
    ]

    col_headers = [f"M{int(c)}" for c in annotations.columns]
    lines.append("| Cohort | " + " | ".join(col_headers) + " |")
    lines.append("|---" * (len(col_headers) + 1) + "|")
    for row_idx in annotations.index:
        cells = [
            str(annotations.loc[row_idx, col]) or "-" for col in annotations.columns
        ]
        lines.append(f"| {int(row_idx)} | " + " | ".join(cells) + " |")

    lines.append("")
    return "\n".join(lines)


def save_markdown_report(result: CohortAnalysisResult, output_path: str | Path) -> Path:
    """Persist the executive Markdown cohort retention report to disk."""
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    report_text = build_markdown_report(result)
    with open(destination, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(report_text)
    logger.info("Saved Markdown cohort report to %s", destination)
    return destination
