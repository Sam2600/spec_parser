"""API tests for the Phase 2 /classify endpoint."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config.settings import settings
from app.definitions.sheet_types import SheetType
from app.main import create_app
from app.services import context_service as context_service_module


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    upload_dir = tmp_path / "uploads"
    output_dir = tmp_path / "output"
    upload_dir.mkdir()
    output_dir.mkdir()
    monkeypatch.setattr(settings, "upload_dir", upload_dir)
    monkeypatch.setattr(settings, "output_dir", output_dir)

    # Force the context service singleton to use a tmp path so the test
    # doesn't pick up a real project_context.json next to the parser.
    monkeypatch.setattr(
        context_service_module,
        "_default_service",
        context_service_module.ContextService(context_path=tmp_path / "no_ctx.json"),
    )

    return TestClient(create_app())


def _inline_workbook() -> dict:
    return {
        "workbook_name": "demo.xlsx",
        "sheet_count": 1,
        "sheets": [
            {
                "sheet_name": "エラー一覧",
                "max_rows": 3,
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
            }
        ],
    }


def test_classify_endpoint_inline_workbook(client: TestClient) -> None:
    r = client.post("/classify", json={"workbook": _inline_workbook(), "save": False})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["workbook_name"] == "demo.xlsx"
    assert body["sheet_count"] == 1
    first = body["result"]["classified_sheets"][0]
    assert first["sheet_type"] == SheetType.ERROR_DEFINITION
    assert 0.0 <= first["confidence"] <= 1.0


def test_classify_endpoint_from_filename(client: TestClient) -> None:
    # Seed a parsed workbook file in the output dir.
    target = settings.output_dir / "demo.json"
    target.write_text(json.dumps(_inline_workbook(), ensure_ascii=False), encoding="utf-8")

    r = client.post("/classify", json={"filename": "demo.json"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["sheet_count"] == 1
    assert body["output_file"]  # saved
    # File saved under output/classified/demo.json
    saved = settings.output_dir / "classified" / "demo.json"
    assert saved.exists()


def test_classify_endpoint_rejects_missing_inputs(client: TestClient) -> None:
    r = client.post("/classify", json={})
    assert r.status_code == 400


def test_classify_endpoint_rejects_both_inputs(client: TestClient) -> None:
    r = client.post(
        "/classify",
        json={"filename": "x.json", "workbook": {"workbook_name": "x", "sheets": []}},
    )
    assert r.status_code == 400


def test_classify_endpoint_404_for_unknown_file(client: TestClient) -> None:
    r = client.post("/classify", json={"filename": "missing.json"})
    assert r.status_code == 404


def test_classify_endpoint_rejects_path_traversal(client: TestClient) -> None:
    r = client.post("/classify", json={"filename": "../etc.json"})
    assert r.status_code == 400


def test_classify_endpoint_applies_context(client: TestClient) -> None:
    workbook = {
        "workbook_name": "demo.xlsx",
        "sheet_count": 1,
        "sheets": [
            {
                "sheet_name": "メモ書き",
                "max_rows": 1,
                "max_columns": 1,
                "merged_ranges": [],
                "cells": [{"row": 1, "column": 1, "coordinate": "A1", "value": "x"}],
            }
        ],
    }
    body = {
        "workbook": workbook,
        "save": False,
        "context": {"sheet_hints": {"メモ": SheetType.BUSINESS_FLOW}},
    }
    r = client.post("/classify", json=body)
    assert r.status_code == 200, r.text
    out = r.json()["result"]["classified_sheets"][0]
    assert out["sheet_type"] == SheetType.BUSINESS_FLOW


def test_sheet_types_endpoint(client: TestClient) -> None:
    r = client.get("/sheet-types")
    assert r.status_code == 200
    types = [t["type"] for t in r.json()["sheet_types"]]
    for expected in (
        SheetType.FORM_DESIGN, SheetType.LIST_DEFINITION,
        SheetType.ERROR_DEFINITION, SheetType.UNKNOWN,
    ):
        assert expected in types


def test_classified_static_endpoint(client: TestClient) -> None:
    # Write a classified file and fetch it back through /classified/{name}.
    classified_dir = settings.output_dir / "classified"
    classified_dir.mkdir(parents=True, exist_ok=True)
    payload = {"workbook_name": "demo.xlsx", "sheet_count": 0, "classified_sheets": []}
    (classified_dir / "demo.json").write_text(json.dumps(payload), encoding="utf-8")

    r = client.get("/classified/demo.json")
    assert r.status_code == 200
    assert r.json() == payload

    r404 = client.get("/classified/missing.json")
    assert r404.status_code == 404

    r_bad = client.get("/classified/notjson.txt")
    assert r_bad.status_code == 400
