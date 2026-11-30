## Summary
<!-- Describe what this pull request changes and why. -->

## Type of Change
- [ ] Bug fix (non-breaking fix for an existing issue)
- [ ] Feature (non-breaking enhancement)
- [ ] Refactoring / documentation / CI update
- [ ] Breaking change

## Verification Checklist
- [ ] `python -m ruff check src tests main.py` passes
- [ ] `python -m ruff format --check src tests main.py` passes
- [ ] `python -m flake8 --max-line-length=120 src tests main.py` passes
- [ ] `python -m mypy --explicit-package-bases src main.py --ignore-missing-imports` passes
- [ ] `python -m pytest tests/ -v --cov=src --cov-fail-under=75` passes offline
- [ ] No secrets, `.env` files, or unexpected changes to `dummy_data.csv`
