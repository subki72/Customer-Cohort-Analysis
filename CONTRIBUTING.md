# Contributing to Customer Cohort Retention Analysis

Thank you for contributing. Please follow the guidelines below so changes stay clean, reproducible, and CI-verified.

## Development Environment

1. Use Python 3.11 or newer.
2. Create an isolated virtual environment and install pinned dependencies:
   ```bash
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # Linux/macOS: source .venv/bin/activate
   python -m pip install -r requirements.txt -r requirements-dev.txt
   ```
3. Optionally install local git hooks:
   ```bash
   pre-commit install
   ```

## Coding & Testing Standards

- Add type hints and Google-style docstrings to all public classes and functions.
- Keep functions focused (`< 50` lines) with shallow nesting (`< 3` levels) and structured logging via `logging.getLogger(__name__)`.
- Keep all automated tests 100% offline (no network downloads or external API calls).
- Do not overwrite tracked `dummy_data.csv` unless explicitly required by a dataset migration.

## Required Pre-PR Checks

All checks below must pass cleanly before opening a pull request:

```bash
python -m ruff check src tests main.py
python -m ruff format --check src tests main.py
python -m flake8 --max-line-length=120 src tests main.py
python -m mypy --explicit-package-bases src main.py --ignore-missing-imports
python -m pytest tests/ -v --cov=src --cov-report=term-missing --cov-fail-under=75
python main.py --health
python main.py --demo --no-save
```
