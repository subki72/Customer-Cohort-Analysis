# ADR 001: Modular Cohort Retention Pipeline, Headless Reporting, and API Boundaries

- **Status**: Accepted
- **Date**: 2026-11-30
- **Authors**: Assubki

## Context

The repository originally consisted solely of a monolithic exploratory Jupyter Notebook (`Cohort.ipynb`) paired with `dummy_data.csv` and a static heatmap (`image.png`). Running the analysis in automated CI/CD or production workloads exposed five structural issues:

1. **Unreproducible synthetic generation**: `Cohort.ipynb` seeded `np.random.seed(42)` without seeding Python's `random` module (`random.choice`) and unconditionally overwrote tracked `dummy_data.csv`.
2. **Unsafe ETL parsing**: `InvoiceDate` parsing lacked `errors="coerce"` and imported unused `pytz`/`dateutil` packages; non-positive `Quantity` and `UnitPrice` values were not filtered before cohort pivoting.
3. **Heatmap `'nan%'` formatting defect**: Formatting `retention_matrix` directly with `'{:.0%}'.format(x)` emitted literal `'nan%'` strings for unobserved future cohort months.
4. **No modular runtime or HTTP contract**: No `src/` package, CLI entrypoint, API server, automated tests, dependency pins, or container packaging existed.
5. **Missing repository security hygiene**: `.gitignore` did not exist to protect `.env` files, keys, or virtual environments.

## Decision

1. **Keep `Cohort.ipynb` intact and remediate bugs directly**: Patch notebook cells in-place while preserving exploratory readability and avoiding unwanted overwrites of `dummy_data.csv` (`REGENERATE_DUMMY=1` opt-in).
2. **Extract reusable library under `src/customer_cohort/`**:
   - `config.py`: Immutable `Settings` dataclass, dotenv loader, and structured logging.
   - `cohort.py`: Vectorized cohort matrix math, explicit schema validation, positive sales filtering, and deterministic synthetic fallback (`np.random.default_rng` + `random.Random`).
   - `reporting.py`: Headless `Figure` + `FigureCanvasAgg` heatmap renderer (avoiding GUI backend failures and global `pyplot` state leaks) and strict JSON (`allow_nan=False`) / Markdown exporters.
   - `api.py`: FastAPI service enforcing Pydantic v2 input schemas, CORS middleware, workspace-confined CSV resolution (`Path.is_relative_to`), and a global exception handler that masks internal errors.
3. **Standardize Python 3.11+ deployment**: Pin 100% of dependencies with `==`, package a multi-stage non-root `python:3.11-slim` Docker image, and enforce Ruff, Flake8, Mypy, Pytest (`>= 75%` coverage), Semgrep, and Trivy in GitHub Actions.

## Alternatives Considered

- **Notebook-only execution via `papermill`**: Rejected because headless notebook execution makes fine-grained unit testing, HTTP request validation, and low-footprint containerization unnecessarily brittle.
- **Allowing arbitrary filesystem CSV paths in `POST /analyze`**: Rejected due to path traversal risk; restricting `csv_path` to `Settings.workspace_root` prevents arbitrary file reads while supporting workspace datasets cleanly.

## Consequences

- **Positive**: 100% offline testability (`>90%` line coverage across `src/customer_cohort/`), strict static typing via Mypy, reproducible CLI/API outputs, and safe container packaging.
- **Trade-offs**: Consumers submitting external datasets over HTTP must pass inline JSON `transactions` (bounded to 50,000 rows) or place CSV files inside the configured workspace root.
