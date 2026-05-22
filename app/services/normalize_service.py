"""Normalization rules (per SDD section 18).

- Trim whitespace
- Remove empty cells (already handled by SheetParser)
- Preserve Japanese text
- Preserve coordinates
- Preserve merged ranges
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class NormalizeService:
    """Applies normalization rules to parsed sheet data."""

    def normalize_sheet(self, sheet_data: dict[str, Any]) -> dict[str, Any]:
        """Normalize a single sheet dict in place-safe manner."""
        cells = sheet_data.get("cells", [])
        normalized_cells = [self._normalize_cell(c) for c in cells]
        # Drop cells whose value normalized to empty AND are not merged
        # (defensive — SheetParser already filters these).
        filtered_cells = [
            c for c in normalized_cells
            if c["value"] is not None or c["is_merged"]
        ]

        return {
            "sheet_name": (sheet_data.get("sheet_name") or "").strip(),
            "max_rows": int(sheet_data.get("max_rows", 0) or 0),
            "max_columns": int(sheet_data.get("max_columns", 0) or 0),
            "merged_ranges": list(sheet_data.get("merged_ranges", [])),
            "cells": filtered_cells,
        }

    def _normalize_cell(self, cell: dict[str, Any]) -> dict[str, Any]:
        """Trim whitespace and ensure consistent typing for a cell dict."""
        value = cell.get("value")
        if isinstance(value, str):
            value = value.strip()
            if value == "":
                value = None

        return {
            "row": int(cell["row"]),
            "column": int(cell["column"]),
            "coordinate": str(cell["coordinate"]),
            "value": value,
            "is_merged": bool(cell.get("is_merged", False)),
        }
