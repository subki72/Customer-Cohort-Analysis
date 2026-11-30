"""CLI and configuration unit/integration tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from main import main
from src.customer_cohort.config import configure_logging, load_settings


def test_cli_health_flag(capsys: pytest.CaptureFixture[str]) -> None:
    # Arrange / Act
    exit_code = main(["--health"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    # Assert
    assert exit_code == 0
    assert payload["status"] == "ok"
    assert payload["service"] == "customer-cohort-analysis"
    assert payload["data_file_present"] is True


def test_cli_demo_writes_artifacts_to_output_dir(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Arrange / Act
    exit_code = main(["--demo", "--output-dir", str(tmp_path)])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    # Assert
    assert exit_code == 0
    assert payload["artifacts_saved"] is True
    assert payload["summary"]["clean_row_count"] > 0
    assert (tmp_path / "cohort_heatmap.png").is_file()
    assert (tmp_path / "cohort_report.json").is_file()
    assert (tmp_path / "cohort_report.md").is_file()


def test_cli_csv_and_no_save_mode(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Arrange
    csv_file = tmp_path / "transactions.csv"
    csv_file.write_text(
        "InvoiceDate,CustomerID,Quantity,UnitPrice\n"
        "01/03/2023 09:00,501,2,10.0\n"
        "02/03/2023 09:00,501,1,15.0\n"
        "01/15/2023 11:00,502,1,20.0\n",
        encoding="utf-8",
    )
    out_dir = tmp_path / "should_not_exist"

    # Act
    exit_code = main(["--csv", str(csv_file), "--output-dir", str(out_dir), "--no-save"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    # Assert
    assert exit_code == 0
    assert payload["artifacts_saved"] is False
    assert payload["summary"]["clean_row_count"] == 3
    assert payload["insights"]["total_cohorts"] == 1
    assert not out_dir.exists()


def test_cli_missing_csv_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        main(["--csv", str(tmp_path / "missing.csv"), "--no-save"])


def test_cli_no_flags_returns_zero(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main([])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "Customer Cohort Retention Analysis CLI" in captured.out


def test_load_settings_env_overrides_and_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    monkeypatch.setenv("COHORT_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("COHORT_RANDOM_SEED", "7")
    monkeypatch.setenv("COHORT_CORS_ORIGINS", "https://a.example, https://b.example")

    # Act
    settings = load_settings()
    logger = configure_logging(settings.log_level)

    # Assert
    assert settings.log_level == "DEBUG"
    assert settings.random_seed == 7
    assert settings.cors_origins == ("https://a.example", "https://b.example")
    assert logger.name == "src.customer_cohort"

    monkeypatch.setenv("COHORT_API_PORT", "0")
    with pytest.raises(ValueError, match="must be positive"):
        load_settings()

    monkeypatch.setenv("COHORT_API_PORT", "8000")
    monkeypatch.setenv("COHORT_LOG_LEVEL", "TRACE")
    with pytest.raises(ValueError, match="Unsupported COHORT_LOG_LEVEL"):
        load_settings()
