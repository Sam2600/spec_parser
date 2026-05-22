"""Pytest fixtures: in-memory and on-disk sample workbooks."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

# Make the application package importable when pytest is invoked from any cwd.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _build_sample_workbook() -> Workbook:
    """Build a workbook covering all SDD test scenarios:

    - Japanese labels
    - Merged cells
    - Empty rows
    - Hidden rows
    - Multiple sheets
    """
    wb = Workbook()

    # Sheet 1: Japanese labels + merged header
    ws1 = wb.active
    ws1.title = "画面設計"
    ws1["A1"] = "Warehouse Master"
    ws1.merge_cells("A1:D1")
    ws1["A2"] = "倉庫名"
    ws1["B2"] = "登録日"
    ws1["A3"] = "東京倉庫"
    ws1["B3"] = "2026-01-01"
    # Leave row 4 empty intentionally
    ws1["A5"] = "  trimmed  "  # whitespace to be normalized

    # Sheet 2: hidden row + multiple data rows
    ws2 = wb.create_sheet(title="一覧")
    ws2["A1"] = "ID"
    ws2["B1"] = "Name"
    ws2["A2"] = 1
    ws2["B2"] = "alpha"
    ws2["A3"] = 2
    ws2["B3"] = "beta"
    ws2.row_dimensions[3].hidden = True  # hidden row, still parsed

    return wb


@pytest.fixture
def sample_workbook_path(tmp_path: Path) -> Path:
    """Yield a freshly-written sample .xlsx in a tmp dir."""
    wb = _build_sample_workbook()
    path = tmp_path / "warehouse.xlsx"
    wb.save(path)
    return path


@pytest.fixture
def empty_workbook_path(tmp_path: Path) -> Path:
    """A workbook with one empty sheet (still a valid .xlsx)."""
    wb = Workbook()
    wb.active.title = "Empty"
    path = tmp_path / "empty.xlsx"
    wb.save(path)
    return path
