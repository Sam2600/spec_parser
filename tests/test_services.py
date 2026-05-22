"""Service-layer tests: normalization, storage, and end-to-end orchestration."""

from __future__ import annotations

import json
from pathlib import Path

from app.services.normalize_service import NormalizeService
from app.services.storage_service import StorageService
from app.services.workbook_service import WorkbookService


def test_normalize_trims_whitespace() -> None:
    svc = NormalizeService()
    raw = {
        "sheet_name": "  Sheet1  ",
        "max_rows": 1,
        "max_columns": 1,
        "merged_ranges": [],
        "cells": [
            {"row": 1, "column": 1, "coordinate": "A1", "value": "  hello  ", "is_merged": False}
        ],
    }
    out = svc.normalize_sheet(raw)
    assert out["sheet_name"] == "Sheet1"
    assert out["cells"][0]["value"] == "hello"


def test_normalize_drops_whitespace_only_values() -> None:
    svc = NormalizeService()
    raw = {
        "sheet_name": "S",
        "max_rows": 1,
        "max_columns": 1,
        "merged_ranges": [],
        "cells": [
            {"row": 1, "column": 1, "coordinate": "A1", "value": "   ", "is_merged": False}
        ],
    }
    out = svc.normalize_sheet(raw)
    assert out["cells"] == []


def test_normalize_keeps_merged_empty_cells() -> None:
    svc = NormalizeService()
    raw = {
        "sheet_name": "S",
        "max_rows": 1,
        "max_columns": 2,
        "merged_ranges": [{"start": "A1", "end": "B1"}],
        "cells": [
            {"row": 1, "column": 2, "coordinate": "B1", "value": None, "is_merged": True}
        ],
    }
    out = svc.normalize_sheet(raw)
    assert len(out["cells"]) == 1
    assert out["cells"][0]["is_merged"] is True


def test_storage_writes_utf8_json(tmp_path: Path) -> None:
    svc = StorageService(output_dir=tmp_path)
    data = {"workbook_name": "テスト.xlsx", "sheet_count": 0, "sheets": []}
    out = svc.save_json(data, "テスト.xlsx")
    assert out.exists()
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["workbook_name"] == "テスト.xlsx"


def test_process_workbook_end_to_end(sample_workbook_path: Path, tmp_path: Path) -> None:
    storage = StorageService(output_dir=tmp_path)
    svc = WorkbookService(storage_service=storage)
    result = svc.process_workbook(sample_workbook_path)

    assert result.workbook_name == "warehouse.xlsx"
    assert result.sheet_count == 2
    assert result.output_file.exists()

    payload = json.loads(result.output_file.read_text(encoding="utf-8"))
    assert payload["workbook_name"] == "warehouse.xlsx"
    assert payload["sheet_count"] == 2
    assert len(payload["sheets"]) == 2

    sheet1 = payload["sheets"][0]
    assert sheet1["sheet_name"] == "画面設計"
    assert any(mr == {"start": "A1", "end": "D1"} for mr in sheet1["merged_ranges"])
    # Japanese text preserved end-to-end
    values = {c["coordinate"]: c["value"] for c in sheet1["cells"]}
    assert values["A2"] == "倉庫名"
    assert values["A3"] == "東京倉庫"
    # Whitespace-trimmed
    assert values["A5"] == "trimmed"


def test_process_empty_workbook(empty_workbook_path: Path, tmp_path: Path) -> None:
    storage = StorageService(output_dir=tmp_path)
    svc = WorkbookService(storage_service=storage)
    result = svc.process_workbook(empty_workbook_path)
    assert result.sheet_count == 1
    payload = json.loads(result.output_file.read_text(encoding="utf-8"))
    assert payload["sheets"][0]["sheet_name"] == "Empty"
    assert payload["sheets"][0]["cells"] == []
