# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| `1.0.x` | Yes |
| `< 1.0.0` | No |

## Security Controls Implemented

- **Environment Isolation**: `.env`, `.env.*`, `*.pem`, and `*.key` files are excluded via `.gitignore`. Copy `.env.example` for local settings and never commit real credentials.
- **Path Traversal Prevention**: `POST /analyze` resolves `csv_path` strictly against `Settings.workspace_root` using `Path.is_relative_to`, rejects null bytes and non-`.csv` files, and returns HTTP `400`/`404` on invalid paths.
- **Input Validation & Bounds**: Pydantic v2 schemas validate payload structures, enforce bounded batch sizes (`<= 50,000` inline rows), and cap CSV ingestion (`COHORT_MAX_CSV_ROWS`).
- **Safe Error Boundaries**: Unhandled exceptions are logged server-side and masked behind generic `{"detail": "Internal server error"}` HTTP `500` responses.
- **Container & Supply-Chain Hardening**: Multi-stage `python:3.11-slim` runtime runs as non-root `appuser` (`uid 10001`), dependencies are pinned with `==`, and CI executes Semgrep SAST, Trivy image scanning, and Dependabot alerts.

## Reporting a Vulnerability

If you discover a security vulnerability, please do **not** open a public issue with exploit details. Instead:

1. Contact the repository maintainer privately via GitHub Security Advisories (`Security -> Advisories -> Report a vulnerability`).
2. Provide reproduction steps, affected component/version, and impact summary.
3. Expect an initial acknowledgment within 72 hours and a coordinated patch timeline for confirmed issues.
