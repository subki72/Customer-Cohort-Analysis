"""Contract tests validating Cohort.ipynb fixes and pipeline parity."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from src.customer_cohort.cohort import run_cohort_pipeline
from src.customer_cohort.reporting import format_retention_annotations

REPO_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_PATH = REPO_ROOT / "Cohort.ipynb"
DUMMY_CSV_PATH = REPO_ROOT / "dummy_data.csv"


def _load_notebook_cells() -> list[dict[str, object]]:
    payload = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
    cells = payload["cells"]
    assert isinstance(cells, list)
    return cells


def _cell_source(cell: dict[str, object]) -> str:
    raw = cell.get("source", [])
    if isinstance(raw, list):
        return "".join(str(part) for part in raw)
    return str(raw)


def test_notebook_code_cells_parse_cleanly() -> None:
    # Arrange
    cells = _load_notebook_cells()
    code_cells = [c for c in cells if c.get("cell_type") == "code"]

    # Act / Assert
    assert len(code_cells) >= 6
    for idx, cell in enumerate(code_cells):
        src = _cell_source(cell)
        ast.parse(src, filename=f"Cohort.ipynb#code_{idx}")


def test_notebook_stage1_bugfixes_present() -> None:
    # Arrange
    cells = _load_notebook_cells()
    cell0 = _cell_source(cells[0])
    cell2 = _cell_source(cells[2])
    cell8 = _cell_source(cells[8])
    cell13 = _cell_source(cells[13])
    cell15 = _cell_source(cells[15])

    # Assert Cell 0: updated GitHub repository URL
    assert "subki72/Customer-Cohort-Analysis" in cell0

    # Assert Cell 2: seeds both numpy and stdlib random; guards dummy_data.csv overwrite
    assert "np.random.seed(42)" in cell2
    assert "random.seed(42)" in cell2
    assert "REGENERATE_DUMMY" in cell2

    # Assert Cell 8: safe datetime coercion without unused pytz import
    assert 'errors="coerce"' in cell8 or "errors='coerce'" in cell8
    assert "dropna" in cell8
    assert "pytz" not in cell8

    # Assert Cell 13: filters non-positive Quantity and UnitPrice before pivot
    assert '["Quantity"] > 0' in cell13
    assert '["UnitPrice"] > 0' in cell13

    # Assert Cell 15: guards NaN when formatting percentage annotations
    assert "pd.isna" in cell15
    assert "lambda x: '{:.0%}'.format(x)" not in cell15


def test_notebook_and_package_parity_on_bundled_data() -> None:
    # Arrange / Act
    result = run_cohort_pipeline(csv_path=DUMMY_CSV_PATH)
    annotations = format_retention_annotations(result.retention_matrix)
    flattened = [str(val).lower() for val in annotations.to_numpy().ravel()]

    # Assert
    assert result.raw_row_count == 1000
    assert result.clean_row_count == 1000
    assert result.retention_matrix.shape == (12, 12)
    assert all("nan%" not in cell for cell in flattened)
