# Customer Cohort Retention Analysis

[![CI Pipeline](https://github.com/subki72/Customer-Cohort-Analysis/actions/workflows/ci.yml/badge.svg)](https://github.com/subki72/Customer-Cohort-Analysis/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115.6-009688)
![License](https://img.shields.io/badge/License-MIT-green)

## Overview

**Customer Cohort Retention Analysis** groups e-commerce customers by their first transaction month (`YYYYMM`) and tracks monthly repeat purchase retention across cohort distances (`M0`, `M1`, ..., `M11`). Originally created as an exploratory Jupyter Notebook (`Cohort.ipynb`), the repository now provides a modular, fully tested Python package (`src/customer_cohort/`), an offline-capable CLI (`main.py`), a FastAPI microservice (`POST /analyze`, `GET /cohort/retention`, `GET /health`), and containerized deployment packaging.

## Key Features

- **Deterministic Synthetic Data & Safe CSV ETL**: Reproducible synthetic generator (`np.random.default_rng` + `random.Random`) and validated CSV loader (`UTF-8` with `ISO-8859-1` fallback).
- **Defensive Data Cleaning**: Coerces malformed `InvoiceDate` strings safely (`errors="coerce"`), drops missing customer IDs, and filters non-positive returns/prices (`Quantity <= 0`, `UnitPrice <= 0`).
- **Cohort Matrix & Insights Engine**: Vectorized monthly cohort indexing, retention rate calculation, average Month-1 drop-off analytics, and top-performing ("golden") cohort identification.
- **Headless Visualization & Strict Reports**: Renders high-DPI Seaborn heatmaps via `FigureCanvasAgg` (zero GUI dependency), strict JSON reports (never emitting `NaN` literals), and executive Markdown tables with guarded percentage annotations (`""` instead of `'nan%'`).
- **Production API & CLI**: FastAPI endpoints with Pydantic v2 validation, CORS controls, workspace-confined CSV path validation, and global error masking.

## Architecture & Project Structure

```text
Customer-Cohort-Analysis/
├── .github/
│   ├── workflows/
│   │   ├── ci.yml                  # Ruff, Flake8, Mypy, Pytest, Semgrep, Docker, Trivy
│   │   └── release.yml             # Tagged v* release packaging
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── dependabot.yml
├── docs/
│   ├── adr/
│   │   └── 001-cohort-retention-architecture.md
│   └── runbook.md
├── src/
│   └── customer_cohort/
│       ├── __init__.py
│       ├── config.py               # Settings dataclass, dotenv loader, structured logging
│       ├── cohort.py               # Synthetic generator, ETL, cohort matrix & insights
│       ├── reporting.py            # Headless Matplotlib heatmap & JSON/MD exporters
│       └── api.py                  # FastAPI service (/health, /cohort/retention, /analyze)
├── tests/
│   ├── test_api.py
│   ├── test_cli.py
│   ├── test_cohort.py
│   ├── test_notebook_contract.py
│   └── test_reporting.py
├── Cohort.ipynb                    # Remediated interactive analysis notebook
├── dummy_data.csv                  # Canonical 1,000-row sample transaction dataset
├── image.png                       # Reference cohort heatmap visualization
├── main.py                         # Offline CLI & Uvicorn entrypoint
├── Dockerfile                      # Multi-stage non-root python:3.11-slim image
├── docker-compose.yml              # Local container service orchestration
├── Makefile                        # Single-command dev & QA workflow
├── pyproject.toml                  # Ruff, Pytest, and Mypy configuration
├── requirements.txt                # Pinned Python 3.11+ runtime dependencies
└── requirements-dev.txt            # Pinned lint and typecheck tooling
```

## Quickstart

### 1. Clone and Configure

```bash
git clone https://github.com/subki72/Customer-Cohort-Analysis.git
cd Customer-Cohort-Analysis
cp .env.example .env
```

### 2. Install Pinned Dependencies

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
```

Or via `make`:

```bash
make install
```

### 3. Run Offline CLI Modes

Check service health and verify bundled dataset presence:

```bash
python main.py --health
```

Run the full offline demo pipeline (generates `outputs/cohort_heatmap.png`, `outputs/cohort_report.json`, and `outputs/cohort_report.md`):

```bash
python main.py --demo
```

Analyze a custom CSV without writing disk artifacts:

```bash
python main.py --csv dummy_data.csv --no-save
```

### 4. Start the FastAPI Service

```bash
python main.py --serve --host 0.0.0.0 --port 8000
```

Available HTTP endpoints:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Liveness and version metadata probe |
| `GET` | `/cohort/retention` | Cohort retention matrix and summary on bundled data |
| `POST` | `/analyze` | Analyze inline JSON `transactions`, workspace `csv_path`, or seeded synthetic `seed` |

Example `POST /analyze` request:

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"seed": 42}'
```

### 5. Run with Docker

```bash
docker compose up --build
```

Or build and verify the non-root container directly:

```bash
docker build -t customer-cohort-analysis:latest .
docker run --rm customer-cohort-analysis:latest python main.py --health
```

## Testing & Quality Gates

Execute all static checks and offline unit/integration tests locally:

```bash
make lint
make typecheck
make test
```

Equivalent direct commands:

```bash
python -m ruff check src tests main.py
python -m ruff format --check src tests main.py
python -m flake8 --max-line-length=120 src tests main.py
python -m mypy --explicit-package-bases src main.py --ignore-missing-imports
python -m pytest tests/ -v --cov=src --cov-report=term-missing --cov-fail-under=75
```

## Results & Retention Heatmap

The cohort pipeline renders monthly retention rates across acquisition cohorts (`YYYYMM`) and cohort distances (`0` to `11`):

![Cohort Retention Heatmap](image.png)

**Key Analytical Signals:**

- **Initial Drop-off (`M0 -> M1`)**: Quantifies onboarding stickiness between first acquisition month and Month 1.
- **Golden Cohort Identification**: Automatically highlights the acquisition cohort with the strongest post-Month-0 average retention.
- **Clean Missing-Period Rendering**: Future unobserved cohort months are masked and annotated as blank (`""`) rather than emitting `'nan%'`.

## Notebook Usage (`Cohort.ipynb`)

`Cohort.ipynb` remains fully synchronized with the production pipeline:

- Seeds both `np.random.seed(42)` and `random.seed(42)` while preserving tracked `dummy_data.csv` unless `REGENERATE_DUMMY=1` is set.
- Parses `InvoiceDate` with `errors="coerce"` and drops malformed rows cleanly.
- Filters non-positive `Quantity` and `UnitPrice` before computing cohort distances.
- Guards `pd.isna` during heatmap annotation formatting.

## Configuration Reference

Runtime behavior can be configured via environment variables (see `.env.example`):

| Variable | Default | Description |
|---|---|---|
| `COHORT_ENV` | `development` | Runtime environment label |
| `COHORT_LOG_LEVEL` | `INFO` | Structured logger verbosity (`DEBUG`–`CRITICAL`) |
| `COHORT_DATA_PATH` | `dummy_data.csv` | Default dataset path inside workspace root |
| `COHORT_OUTPUT_DIR` | `outputs` | Artifact directory for CLI PNG/JSON/MD outputs |
| `COHORT_RANDOM_SEED` | `42` | Deterministic seed for synthetic fallback generation |
| `COHORT_MAX_CSV_ROWS` | `250000` | Maximum CSV rows loaded per request |
| `COHORT_API_HOST` | `0.0.0.0` | FastAPI bind address |
| `COHORT_API_PORT` | `8000` | FastAPI listen port |
| `COHORT_CORS_ORIGINS` | `http://localhost:3000,http://localhost:8000` | Comma-separated allowed CORS origins |

## License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for full terms.
