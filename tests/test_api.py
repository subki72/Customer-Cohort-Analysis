"""Integration tests for FastAPI cohort retention endpoints and error boundaries."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.customer_cohort import api as api_module
from src.customer_cohort.api import create_app
from src.customer_cohort.config import Settings


def test_health_endpoint(tmp_path: Path) -> None:
    # Arrange
    app = create_app(Settings(workspace_root=tmp_path))
    client = TestClient(app)

    # Act
    response = client.get("/health")

    # Assert
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "customer-cohort-analysis"


def test_default_cohort_retention_endpoint() -> None:
    # Arrange
    client = TestClient(create_app())

    # Act
    response = client.get("/cohort/retention")

    # Assert
    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["clean_row_count"] > 0
    assert payload["insights"]["total_cohorts"] >= 1
    serialized_annots = str(payload["retention_annotations"]).lower()
    assert "nan%" not in serialized_annots


def test_analyze_inline_transactions_filters_invalid_rows(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(create_app(Settings(workspace_root=tmp_path)))
    request_body = {
        "transactions": [
            {
                "InvoiceDate": "01/05/2023 09:00",
                "CustomerID": "U1",
                "Quantity": 2,
                "UnitPrice": 15.0,
            },
            {
                "InvoiceDate": "02/05/2023 10:00",
                "CustomerID": "U1",
                "Quantity": 1,
                "UnitPrice": 20.0,
            },
            {
                "InvoiceDate": "02/06/2023 10:00",
                "CustomerID": "U2",
                "Quantity": -3,
                "UnitPrice": 20.0,
            },
        ]
    }

    # Act
    response = client.post("/analyze", json=request_body)

    # Assert
    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["raw_row_count"] == 3
    assert payload["summary"]["clean_row_count"] == 2
    assert payload["summary"]["dropped_row_count"] == 1
    assert payload["retention_annotations"]["202301"]["1"] == "100%"


def test_analyze_all_invalid_transactions_returns_400(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(create_app(Settings(workspace_root=tmp_path)))

    # Act
    response = client.post(
        "/analyze",
        json={
            "transactions": [
                {
                    "InvoiceDate": "01/01/2023 09:00",
                    "CustomerID": "U1",
                    "Quantity": 0,
                    "UnitPrice": 10.0,
                }
            ]
        },
    )

    # Assert
    assert response.status_code == 400
    assert "No valid transactions" in response.json()["detail"]


def test_analyze_rejects_path_traversal_and_missing_csv(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(create_app(Settings(workspace_root=tmp_path)))
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("not csv", encoding="utf-8")

    # Act
    traversal = client.post("/analyze", json={"csv_path": "../../etc/passwd"})
    wrong_ext = client.post("/analyze", json={"csv_path": "notes.txt"})
    missing = client.post("/analyze", json={"csv_path": "absent.csv"})
    ambiguous = client.post(
        "/analyze",
        json={
            "csv_path": "absent.csv",
            "transactions": [
                {
                    "InvoiceDate": "01/01/2023 09:00",
                    "CustomerID": "U1",
                    "Quantity": 1,
                    "UnitPrice": 10.0,
                }
            ],
        },
    )

    # Assert
    assert traversal.status_code == 400
    assert wrong_ext.status_code == 400
    assert missing.status_code == 404
    assert ambiguous.status_code == 422


def test_analyze_workspace_csv_success(tmp_path: Path) -> None:
    # Arrange
    csv_file = tmp_path / "sample.csv"
    csv_file.write_text(
        "InvoiceDate,CustomerID,Quantity,UnitPrice\n"
        "01/04/2023 10:00,101,2,10.0\n"
        "02/04/2023 11:00,101,1,12.0\n"
        "01/09/2023 12:00,102,3,8.0\n",
        encoding="utf-8",
    )
    client = TestClient(create_app(Settings(workspace_root=tmp_path)))

    # Act
    response = client.post("/analyze", json={"csv_path": "sample.csv"})

    # Assert
    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["clean_row_count"] == 3
    assert payload["retention_rates"]["202301"]["1"] == pytest.approx(0.5)


def test_global_exception_handler_masks_internal_errors(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # Arrange
    def broken_pipeline(*args: object, **kwargs: object) -> object:
        raise RuntimeError("sensitive internal stack trace detail")

    monkeypatch.setattr(api_module, "run_cohort_pipeline", broken_pipeline)
    client = TestClient(
        create_app(Settings(workspace_root=tmp_path)),
        raise_server_exceptions=False,
    )

    # Act
    response = client.post("/analyze", json={"seed": 7})

    # Assert
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
