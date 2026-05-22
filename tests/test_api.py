"""API tests for /health and /upload."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config.settings import settings
from app.main import create_app


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Build a TestClient with upload/output dirs redirected to tmp_path."""
    upload_dir = tmp_path / "uploads"
    output_dir = tmp_path / "output"
    upload_dir.mkdir()
    output_dir.mkdir()
    monkeypatch.setattr(settings, "upload_dir", upload_dir)
    monkeypatch.setattr(settings, "output_dir", output_dir)
    return TestClient(create_app())


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_upload_valid_workbook(client: TestClient, sample_workbook_path: Path) -> None:
    with sample_workbook_path.open("rb") as f:
        r = client.post(
            "/upload",
            files={
                "file": (
                    "warehouse.xlsx",
                    f,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["workbook_name"] == "warehouse.xlsx"
    assert body["sheet_count"] == 2
    assert body["output_file"].endswith("warehouse.json")


def test_upload_rejects_wrong_extension(client: TestClient) -> None:
    r = client.post(
        "/upload",
        files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert r.status_code == 400
    assert "Unsupported file type" in r.json()["detail"]


def test_upload_rejects_empty_file(client: TestClient) -> None:
    r = client.post(
        "/upload",
        files={"file": ("empty.xlsx", io.BytesIO(b""), "application/octet-stream")},
    )
    assert r.status_code == 400


def test_upload_rejects_corrupted_xlsx(client: TestClient) -> None:
    r = client.post(
        "/upload",
        files={"file": ("broken.xlsx", io.BytesIO(b"not really an excel file"), "application/octet-stream")},
    )
    assert r.status_code == 400
    assert "Corrupted" in r.json()["detail"] or "Invalid" in r.json()["detail"]


def test_upload_requires_file(client: TestClient) -> None:
    r = client.post("/upload")
    # FastAPI returns 422 when the required form field is missing.
    assert r.status_code == 422
