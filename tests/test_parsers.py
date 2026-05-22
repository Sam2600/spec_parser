"""Parser-level tests: workbook loading, sheet extraction, merged ranges, cells."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.parsers.sheet_parser import SheetParser
from app.parsers.workbook_parser import WorkbookParser


def test_workbook_loads_and_lists_sheets(sample_workbook_path: Path) -> None:
    parser = WorkbookParser()
    parser.load_workbook(sample_workbook_path)
    names = parser.get_sheet_names()
    assert names == ["画面設計", "一覧"]


def test_workbook_metadata(sample_workbook_path: Path) -> None:
    parser = WorkbookParser()
    parser.load_workbook(sample_workbook_path)
    meta = parser.get_workbook_metadata()
    assert meta["workbook_name"] == "warehouse.xlsx"
    assert meta["sheet_count"] == 2
    assert meta["sheet_names"] == ["画面設計", "一覧"]


def test_workbook_load_missing_file(tmp_path: Path) -> None:
    parser = WorkbookParser()
    with pytest.raises(FileNotFoundError):
        parser.load_workbook(tmp_path / "does_not_exist.xlsx")


def test_workbook_requires_load_before_use() -> None:
    parser = WorkbookParser()
    with pytest.raises(RuntimeError):
        parser.get_sheet_names()


def test_sheet_extract_dimensions(sample_workbook_path: Path) -> None:
    wp = WorkbookParser()
    wp.load_workbook(sample_workbook_path)
    sp = SheetParser()
    rows, cols = sp.extract_dimensions(wp.workbook["画面設計"])
    assert rows >= 5
    assert cols >= 4


def test_sheet_extract_merged_ranges(sample_workbook_path: Path) -> None:
    wp = WorkbookParser()
    wp.load_workbook(sample_workbook_path)
    sp = SheetParser()
    ranges = sp.extract_merged_ranges(wp.workbook["画面設計"])
    assert {"start": "A1", "end": "D1"} in ranges


def test_sheet_extract_cells_preserves_japanese(sample_workbook_path: Path) -> None:
    wp = WorkbookParser()
    wp.load_workbook(sample_workbook_path)
    sp = SheetParser()
    cells = sp.extract_cells(wp.workbook["画面設計"])
    coord_map = {c["coordinate"]: c for c in cells}
    assert coord_map["A1"]["value"] == "Warehouse Master"
    assert coord_map["A1"]["is_merged"] is True
    assert coord_map["A2"]["value"] == "倉庫名"
    assert coord_map["A3"]["value"] == "東京倉庫"


def test_sheet_extract_cells_skips_empty_non_merged(sample_workbook_path: Path) -> None:
    wp = WorkbookParser()
    wp.load_workbook(sample_workbook_path)
    sp = SheetParser()
    cells = sp.extract_cells(wp.workbook["画面設計"])
    # Row 4 is intentionally empty — no coordinate on row 4 should appear.
    assert not any(c["row"] == 4 for c in cells)


def test_extract_sheet_returns_all_fields(sample_workbook_path: Path) -> None:
    wp = WorkbookParser()
    wp.load_workbook(sample_workbook_path)
    sp = SheetParser()
    sheet = sp.extract_sheet(wp.workbook["一覧"])
    assert sheet["sheet_name"] == "一覧"
    assert sheet["max_rows"] >= 3
    assert sheet["max_columns"] >= 2
    assert isinstance(sheet["merged_ranges"], list)
    assert isinstance(sheet["cells"], list)
    # Hidden row 3 should still be parsed.
    assert any(c["row"] == 3 for c in sheet["cells"])
