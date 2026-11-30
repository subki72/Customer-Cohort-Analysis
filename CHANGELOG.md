# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-30

### Added
- Modular production package `src/customer_cohort/` (`config.py`, `cohort.py`, `reporting.py`, `api.py`).
- Offline CLI entrypoint `main.py` supporting `--health`, `--demo`, `--csv`, `--output-dir`, `--no-save`, and `--serve`.
- FastAPI HTTP service with `GET /health`, `GET /cohort/retention`, and `POST /analyze`, Pydantic v2 schemas, CORS policy, workspace-confined CSV validation, and centralized exception handler.
- Headless Matplotlib/Seaborn heatmap exporter (`FigureCanvasAgg`) and strict JSON/Markdown executive report generators.
- Comprehensive offline test suite (`tests/test_cohort.py`, `tests/test_reporting.py`, `tests/test_api.py`, `tests/test_cli.py`, `tests/test_notebook_contract.py`) enforcing >90% coverage.
- Multi-stage non-root `Dockerfile`, `docker-compose.yml`, `Makefile`, pinned `requirements.txt` / `requirements-dev.txt`, and `.env.example`.
- GitHub Actions CI/CD workflows (`.github/workflows/ci.yml`, `.github/workflows/release.yml`), Dependabot configuration, pre-commit hooks, PR template, runbook, and ADR documentation.

### Fixed
- Added explicit `.gitignore` protecting `.env`, `.env.*`, keys, virtualenvs, caches, and runtime outputs.
- Fixed `Cohort.ipynb` seeding (`random.seed(42)` + `np.random.seed(42)`) and guarded `dummy_data.csv` against unintended overwrites (`REGENERATE_DUMMY=1`).
- Replaced unsafe datetime parsing and unused `pytz`/`dateutil` imports in `Cohort.ipynb` with `pd.to_datetime(..., errors="coerce")` and `NaT` row removal.
- Added `Quantity > 0` and `UnitPrice > 0` consistency guards before cohort pivot calculation.
- Fixed heatmap annotation formatting so `NaN` cells emit `""` instead of `'nan%'`.
- Corrected repository clone URL and heatmap alt text in `README.md`.

## [0.1.0] - 2025-01-01

### Added
- Initial exploratory `Cohort.ipynb` analysis, `dummy_data.csv`, `image.png`, and MIT `LICENSE`.
