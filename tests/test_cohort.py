"""Unit tests for synthetic generation, ETL cleaning, and cohort retention math."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.customer_cohort.cohort import (
    clean_transactions,
    compute_cohort_matrix,
    generate_synthetic_transactions,
    load_transactions_csv,
    run_cohort_pipeline,
    summarize_retention_insights,
)


def test_generate_synthetic_transactions_is_deterministic() -> None:
    # Arrange / Act
    first = generate_synthetic_transactions(n_rows=50, n_customers=15, seed=42)
    second = generate_synthetic_transactions(n_rows=50, n_customers=15, seed=42)
    different = generate_synthetic_transactions(n_rows=50, n_customers=15, seed=99)

    # Assert
    pd.testing.assert_frame_equal(first, second)
    assert len(first) == 50
    assert not first["CustomerID"].equals(different["CustomerID"])


@pytest.mark.parametrize(
    ("n_rows", "n_customers", "seed"),
    [(0, 10, 42), (-5, 10, 42), (10, 0, 42), (10, 10, -1)],
)
def test_generate_synthetic_transactions_rejects_invalid_params(
    n_rows: int,
    n_customers: int,
    seed: int,
) -> None:
    with pytest.raises(ValueError):
        generate_synthetic_transactions(n_rows=n_rows, n_customers=n_customers, seed=seed)


def test_clean_transactions_filters_invalid_dates_quantities_and_prices() -> None:
    # Arrange
    raw_df = pd.DataFrame(
        {
            "InvoiceDate": [
                "01/05/2023 10:00",
                "invalid-date",
                "02/10/2023 11:00",
                "02/11/2023 12:00",
                "02/12/2023 13:00",
            ],
            "CustomerID": [101, 102, None, 104, 105],
            "Quantity": [3, 2, 1, -4, 5],
            "UnitPrice": [25.0, 10.0, 15.0, 12.0, 0.0],
        }
    )

    # Act
    cleaned, dropped_count = clean_transactions(raw_df)

    # Assert
    assert len(cleaned) == 1
    assert dropped_count == 4
    assert int(cleaned.iloc[0]["CustomerID"]) == 101
    assert int(cleaned.iloc[0]["cohort"]) == 202301


def test_clean_transactions_missing_schema_raises_value_error() -> None:
    bad_df = pd.DataFrame({"InvoiceDate": ["01/01/2023 09:00"], "CustomerID": [1]})

    with pytest.raises(ValueError, match="Missing required transaction columns"):
        clean_transactions(bad_df)


def test_compute_cohort_matrix_exact_retention_math() -> None:
    # Arrange
    raw_df = pd.DataFrame(
        {
            "InvoiceDate": [
                "01/05/2023 09:00",
                "02/08/2023 10:00",
                "01/15/2023 11:00",
                "02/20/2023 12:00",
            ],
            "CustomerID": ["C1", "C1", "C2", "C3"],
            "Quantity": [2, 1, 3, 2],
            "UnitPrice": [10.0, 15.0, 20.0, 30.0],
        }
    )
    cleaned, dropped = clean_transactions(raw_df)

    # Act
    counts, retention = compute_cohort_matrix(cleaned)
    insights = summarize_retention_insights(counts, retention)

    # Assert
    assert dropped == 0
    assert counts.loc[202301, 0] == 2
    assert counts.loc[202301, 1] == 1
    assert retention.loc[202301, 0] == pytest.approx(1.0)
    assert retention.loc[202301, 1] == pytest.approx(0.5)
    assert pd.isna(retention.loc[202302, 1])
    assert insights["total_cohorts"] == 2
    assert insights["total_acquired_customers"] == 3
    assert insights["avg_month_1_retention"] == pytest.approx(0.5)
    assert insights["avg_month_1_dropoff"] == pytest.approx(0.5)
    assert insights["golden_cohort"] == "202301"


def test_compute_cohort_matrix_rejects_empty_dataframe() -> None:
    empty_df = pd.DataFrame(columns=["InvoiceDate", "CustomerID", "Quantity", "UnitPrice"])

    with pytest.raises(ValueError, match="empty cleaned transactions"):
        compute_cohort_matrix(empty_df)


def test_load_transactions_csv_errors_and_iso8859_fallback(tmp_path: Path) -> None:
    # Arrange
    missing = tmp_path / "missing.csv"
    bad_ext = tmp_path / "notes.txt"
    bad_ext.write_text("hello", encoding="utf-8")

    iso_csv = tmp_path / "iso_sales.csv"
    iso_csv.write_bytes(
        "InvoiceDate,CustomerID,Quantity,UnitPrice,Description\n"
        "03/01/2023 08:00,201,4,12.50,Café Blend\n".encode("ISO-8859-1")
    )

    # Act & Assert
    with pytest.raises(FileNotFoundError):
        load_transactions_csv(missing)

    with pytest.raises(ValueError, match=r"\.csv"):
        load_transactions_csv(bad_ext)

    loaded = load_transactions_csv(iso_csv)
    assert len(loaded) == 1
    assert loaded.loc[0, "Description"] == "Café Blend"


def test_run_cohort_pipeline_offline_synthetic_and_bundled_csv() -> None:
    # Arrange
    bundled = Path(__file__).resolve().parents[1] / "dummy_data.csv"

    # Act
    synthetic_res = run_cohort_pipeline(csv_path=None, seed=42, n_rows=200, n_customers=40)
    bundled_res = run_cohort_pipeline(csv_path=bundled)

    # Assert
    assert synthetic_res.clean_row_count == 200
    assert synthetic_res.retention_matrix.shape[0] >= 1
    assert bundled_res.clean_row_count == 1000
    assert bundled_res.dropped_row_count == 0
    assert bundled_res.insights["total_cohorts"] == 12
