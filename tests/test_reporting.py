"""Unit tests for headless heatmap rendering and JSON/Markdown report exporters."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.customer_cohort.cohort import run_cohort_pipeline
from src.customer_cohort.reporting import (
    build_json_report,
    build_markdown_report,
    format_retention_annotations,
    save_json_report,
    save_markdown_report,
    save_retention_heatmap,
)


def test_format_retention_annotations_guards_nan() -> None:
    # Arrange
    retention = pd.DataFrame(
        {
            0: [1.0, 1.0],
            1: [0.5, np.nan],
            2: [0.25, np.nan],
        },
        index=[202301, 202302],
    )

    # Act
    annot = format_retention_annotations(retention)

    # Assert
    assert annot.loc[202301, 0] == "100%"
    assert annot.loc[202301, 1] == "50%"
    assert annot.loc[202301, 2] == "25%"
    assert annot.loc[202302, 1] == ""
    assert annot.loc[202302, 2] == ""
    flattened = [str(val).lower() for val in annot.to_numpy().ravel()]
    assert all("nan%" not in cell for cell in flattened)


def test_save_retention_heatmap_creates_valid_png(tmp_path: Path) -> None:
    # Arrange
    result = run_cohort_pipeline(csv_path=None, seed=42, n_rows=150, n_customers=30)
    out_png = tmp_path / "charts" / "cohort_heatmap.png"

    # Act
    written = save_retention_heatmap(result.retention_matrix, out_png)

    # Assert
    assert written == out_png
    assert out_png.is_file()
    raw_bytes = out_png.read_bytes()
    assert raw_bytes.startswith(b"\x89PNG")
    assert len(raw_bytes) > 1024


def test_save_retention_heatmap_rejects_empty_matrix(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="empty retention matrix"):
        save_retention_heatmap(pd.DataFrame(), tmp_path / "empty.png")


def test_save_json_report_disallows_nan_literals(tmp_path: Path) -> None:
    # Arrange
    result = run_cohort_pipeline(csv_path=None, seed=42, n_rows=120, n_customers=25)
    out_json = tmp_path / "cohort_report.json"

    # Act
    save_json_report(result, out_json)
    raw_text = out_json.read_text(encoding="utf-8")
    parsed = json.loads(raw_text)

    # Assert
    assert "NaN" not in raw_text
    assert "nan%" not in raw_text.lower()
    assert parsed["summary"]["clean_row_count"] == 120
    assert build_json_report(result)["insights"]["total_cohorts"] >= 1


def test_save_markdown_report_contains_executive_metrics_and_table(
    tmp_path: Path,
) -> None:
    # Arrange
    result = run_cohort_pipeline(csv_path=None, seed=42, n_rows=120, n_customers=25)
    out_md = tmp_path / "cohort_report.md"

    # Act
    save_markdown_report(result, out_md)
    content = out_md.read_text(encoding="utf-8")

    # Assert
    assert "# Customer Cohort Retention Report" in content
    assert "## Retention Percentage Matrix" in content
    assert "| Cohort |" in content
    assert build_markdown_report(result) == content
