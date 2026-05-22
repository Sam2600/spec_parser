"""Workbook-level parser.

Responsibilities (per SDD section 8):
- Load workbook
- Extract workbook metadata
- List sheet names

It does NOT normalize data, save files, or handle APIs.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.workbook import Workbook

logger = logging.getLogger(__name__)


class WorkbookParser:
    """Thin wrapper around openpyxl for workbook-level operations."""

    def __init__(self) -> None:
        self._workbook: Workbook | None = None
        self._file_path: Path | None = None

    def load_workbook(self, file_path: str | Path) -> Workbook:
        """Load an .xlsx file and cache the workbook for subsequent calls.

        ``data_only=False`` so formulas are preserved as strings rather than
        their last cached value; ``read_only=False`` so we can access
        ``merged_cells`` (read_only mode does not expose them reliably).
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Workbook not found: {path}")

        logger.info("Loading workbook: %s", path)
        self._workbook = load_workbook(filename=str(path), data_only=False, read_only=False)
        self._file_path = path
        return self._workbook

    def get_sheet_names(self) -> list[str]:
        """Return ordered list of worksheet names."""
        wb = self._require_workbook()
        return list(wb.sheetnames)

    def get_workbook_metadata(self) -> dict[str, Any]:
        """Return minimal metadata about the loaded workbook."""
        wb = self._require_workbook()
        assert self._file_path is not None  # for type checker
        return {
            "workbook_name": self._file_path.name,
            "sheet_count": len(wb.sheetnames),
            "sheet_names": list(wb.sheetnames),
        }

    @property
    def workbook(self) -> Workbook:
        """Expose the underlying openpyxl Workbook for downstream parsers."""
        return self._require_workbook()

    def _require_workbook(self) -> Workbook:
        if self._workbook is None:
            raise RuntimeError("Workbook not loaded. Call load_workbook() first.")
        return self._workbook
