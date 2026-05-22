"""Service-layer tests for Phase 2: context + classification orchestration."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.config.settings import settings
from app.definitions.sheet_types import SheetType
from app.schemas.project_context_schema import ProjectContext
from app.services.classification_service import ClassificationService
from app.services.context_service import ContextService


# ---------------------------------------------------------------------------
# ContextService
# ---------------------------------------------------------------------------


def test_context_load_default_is_valid(tmp_path: Path) -> None:
    svc = ContextService(context_path=tmp_path / "missing.json")
    ctx = svc.load_default()
    assert ctx.project_type == "generic"
    assert "倉庫" in ctx.terminology


def test_context_load_from_disk_returns_none_when_missing(tmp_path: Path) -> None:
    svc = ContextService(context_path=tmp_path / "nope.json")
    assert svc.load_from_disk() is None


def test_context_load_from_disk_reads_valid_file(tmp_path: Path) -> None:
    path = tmp_path / "ctx.json"
    path.write_text(
        json.dumps(
            {
                "project_type": "WMS",
                "terminology": {"荷主": "owner"},
                "sheet_hints": {"一覧項目": SheetType.LIST_DEFINITION},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    svc = ContextService(context_path=path)
    loaded = svc.load_from_disk()
    assert loaded is not None
    assert loaded.project_type == "WMS"
    assert loaded.sheet_hints["一覧項目"] == SheetType.LIST_DEFINITION


def test_context_load_from_disk_raises_on_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{ not valid", encoding="utf-8")
    svc = ContextService(context_path=path)
    with pytest.raises(ValueError):
        svc.load_from_disk()


def test_context_resolve_merges_overrides(tmp_path: Path) -> None:
    svc = ContextService(context_path=tmp_path / "nope.json")
    merged = svc.resolve(
        {"project_type": "WMS", "sheet_hints": {"確定": SheetType.REGISTER_LOGIC}}
    )
    assert merged.project_type == "WMS"
    # defaults preserved
    assert "倉庫" in merged.terminology
    # override added
    assert merged.sheet_hints["確定"] == SheetType.REGISTER_LOGIC


def test_context_save_and_reload(tmp_path: Path) -> None:
    path = tmp_path / "ctx.json"
    svc = ContextService(context_path=path)
    svc.save_to_disk(ProjectContext(project_type="X"))
    assert path.is_file()
    again = ContextService(context_path=path).load_from_disk()
    assert again is not None and again.project_type == "X"


# ---------------------------------------------------------------------------
# ClassificationService
# ---------------------------------------------------------------------------


def _sample_workbook_json() -> dict:
    return {
        "workbook_name": "warehouse.xlsx",
        "sheet_count": 2,
        "sheets": [
            {
                "sheet_name": "画面設計",
                "max_rows": 5,
                "max_columns": 3,
                "merged_ranges": [],
                "cells": [
                    {"row": 1, "column": 1, "coordinate": "A1", "value": "ラベル"},
                    {"row": 1, "column": 2, "coordinate": "B1", "value": "Warehouse ID"},
                    {"row": 2, "column": 1, "coordinate": "A2", "value": "ラベル"},
                    {"row": 2, "column": 2, "coordinate": "B2", "value": "倉庫名"},
                    {"row": 3, "column": 1, "coordinate": "A3", "value": "ボタン"},
                    {"row": 3, "column": 2, "coordinate": "B3", "value": "登録"},
                    {"row": 4, "column": 1, "coordinate": "A4", "value": "ラベル"},
                    {"row": 4, "column": 2, "coordinate": "B4", "value": "備考"},
                    {"row": 5, "column": 1, "coordinate": "A5", "value": "required"},
                ],
            },
            {
                "sheet_name": "エラー一覧",
                "max_rows": 4,
                "max_columns": 2,
                "merged_ranges": [],
                "cells": [
                    {"row": 1, "column": 1, "coordinate": "A1", "value": "エラーコード"},
                    {"row": 1, "column": 2, "coordinate": "B1", "value": "エラーメッセージ"},
                    {"row": 2, "column": 1, "coordinate": "A2", "value": "E001"},
                    {"row": 2, "column": 2, "coordinate": "B2", "value": "必須項目です"},
                    {"row": 3, "column": 1, "coordinate": "A3", "value": "E002"},
                    {"row": 3, "column": 2, "coordinate": "B3", "value": "形式エラー"},
                ],
            },
        ],
    }


def test_classification_service_classifies_inline_workbook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "output_dir", tmp_path)
    # Service shouldn't pull from a real on-disk context during the test.
    ctx_svc = ContextService(context_path=tmp_path / "no_ctx.json")
    svc = ClassificationService(context_service=ctx_svc)

    outcome = svc.classify_workbook(_sample_workbook_json())
    assert outcome.sheet_count == 2
    assert outcome.output_file.exists()
    types = [s.sheet_type for s in outcome.result.classified_sheets]
    assert SheetType.FORM_DESIGN in types
    assert SheetType.ERROR_DEFINITION in types


def test_classification_service_does_not_save_when_disabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "output_dir", tmp_path)
    ctx_svc = ContextService(context_path=tmp_path / "no_ctx.json")
    svc = ClassificationService(context_service=ctx_svc)

    outcome = svc.classify_workbook(_sample_workbook_json(), save=False)
    # Empty Path() stringifies to "." — confirm we did not write a file.
    assert str(outcome.output_file) == "."
    # No JSON file created under classified/
    assert not list(tmp_path.rglob("warehouse.json"))


def test_classification_service_load_from_filename(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "output_dir", tmp_path)
    workbook_json = _sample_workbook_json()
    (tmp_path / "warehouse.json").write_text(
        json.dumps(workbook_json, ensure_ascii=False), encoding="utf-8"
    )
    ctx_svc = ContextService(context_path=tmp_path / "no_ctx.json")
    svc = ClassificationService(context_service=ctx_svc)

    outcome = svc.classify_from_filename("warehouse.json")
    assert outcome.sheet_count == 2
    assert outcome.output_file.exists()


def test_classification_service_filename_rejects_traversal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "output_dir", tmp_path)
    ctx_svc = ContextService(context_path=tmp_path / "no_ctx.json")
    svc = ClassificationService(context_service=ctx_svc)
    with pytest.raises(ValueError):
        svc.load_workbook_json("../etc/passwd")
    with pytest.raises(ValueError):
        svc.load_workbook_json("evil/file.json")


def test_classification_service_context_hint_changes_outcome(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "output_dir", tmp_path)
    ctx_svc = ContextService(context_path=tmp_path / "no_ctx.json")
    svc = ClassificationService(context_service=ctx_svc)

    workbook = {
        "workbook_name": "wb.xlsx",
        "sheet_count": 1,
        "sheets": [
            {
                "sheet_name": "メモ書き",
                "max_rows": 1,
                "max_columns": 1,
                "merged_ranges": [],
                "cells": [
                    {"row": 1, "column": 1, "coordinate": "A1", "value": "覚書"},
                ],
            }
        ],
    }

    # Without context: should fall into unknown.
    base = svc.classify_workbook(workbook, save=False)
    assert base.result.classified_sheets[0].sheet_type == SheetType.UNKNOWN

    # With a hint mapping the substring to BUSINESS_FLOW.
    biased = svc.classify_workbook(
        workbook,
        context={"sheet_hints": {"メモ": SheetType.BUSINESS_FLOW}},
        save=False,
    )
    assert biased.result.classified_sheets[0].sheet_type == SheetType.BUSINESS_FLOW
