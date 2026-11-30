# Operational Runbook: Customer Cohort Retention Service

## 1. Service Overview

The Customer Cohort Retention service provides offline batch CLI execution (`main.py`) and an HTTP FastAPI microservice (`src/customer_cohort/api.py`) backed by the ETL and cohort retention library (`src/customer_cohort/cohort.py`) and headless Matplotlib reporter (`src/customer_cohort/reporting.py`).

## 2. Startup & Health Verification

### Local Python Execution

```bash
python main.py --health
python main.py --demo
python main.py --serve --host 0.0.0.0 --port 8000
```

### Containerized Execution

```bash
docker compose up -d --build
curl -f http://localhost:8000/health
```

Expected healthy response (`HTTP 200`):

```json
{
  "status": "ok",
  "service": "customer-cohort-analysis",
  "version": "1.0.0"
}
```

## 3. Monitoring & Log Signals

All modules emit structured logs using format:

```text
YYYY-MM-DD HH:MM:SS,mmm | LEVEL | module | message
```

Key log signals to monitor:

- `INFO | src.customer_cohort.cohort | Loaded N rows from CSV ...` — normal CSV ingestion.
- `WARNING | src.customer_cohort.cohort | Filtered X invalid transaction rows out of Y` — elevated invalid dates, missing `CustomerID`, or returns (`Quantity <= 0`, `UnitPrice <= 0`). Investigate upstream ETL if drop rate spikes unexpectedly.
- `ERROR | src.customer_cohort.api | Unhandled error for request path=...` — unexpected server exception masked behind HTTP `500`.

## 4. Common Incident Triage

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `HTTP 400: csv_path must remain inside the workspace root` | Caller passed `..` traversal or external absolute path | Restrict `csv_path` to files inside configured workspace root. |
| `HTTP 400: Missing required transaction columns` | Input CSV lacks `InvoiceDate`, `CustomerID`, `Quantity`, or `UnitPrice` | Verify CSV header casing and delimiters before ingestion. |
| `HTTP 400: No valid transactions remain after filtering` | All submitted rows had `NaT` dates, null `CustomerID`, or `Quantity/UnitPrice <= 0` | Inspect source records for unparseable dates or return-only batches. |
| `HTTP 404: Requested CSV file does not exist` | Missing or misspelled CSV path | Confirm file exists under `Settings.workspace_root` (default repo root). |
| Matplotlib GUI error in headless container | `MPLBACKEND` overridden away from `Agg` | Ensure `MPLBACKEND=Agg` (reporting module also forces `FigureCanvasAgg`). |
| Permission denied writing `outputs/` in container | Host bind mount UID mismatch | Ensure mounted directory is writable by UID `10001` (`appuser`) or use `--no-save`. |

## 5. Rollback Procedure

1. Identify the last known-good semantic release tag (e.g., `v1.0.0`).
2. Re-deploy or check out the stable tag:
   ```bash
   git checkout v1.0.0
   docker compose up -d --build
   ```
3. Re-verify `GET /health` and `GET /cohort/retention` return `HTTP 200` with zero `'nan%'` annotations.
