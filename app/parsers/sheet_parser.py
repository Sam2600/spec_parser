"""Sheet-level parser.

Responsibilities (per SDD section 9):
- Extract cells
- Extract merged ranges
- Extract dimensions
- Extract raw sheet structures
"""

from __future__ import annotations

import logging
from typing import Any

from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.utils.excel_helper import value_to_string

logger = logging.getLogger(__name__)


class SheetParser:
    """Extracts raw structural data from an openpyxl Worksheet."""

    def extract_dimensions(self, worksheet: Worksheet) -> tuple[int, int]:
        """Return ``(max_rows, max_columns)`` for the worksheet.

        openpyxl returns ``None`` for empty sheets; we coerce to 0.
        """
        max_rows = worksheet.max_row or 0
        max_columns = worksheet.max_column or 0
        return max_rows, max_columns

    def extract_merged_ranges(self, worksheet: Worksheet) -> list[dict[str, str]]:
        """Return merged ranges as ``[{'start': 'A1', 'end': 'D1'}, ...]``."""
        ranges: list[dict[str, str]] = []
        for merged in worksheet.merged_cells.ranges:
            start = f"{get_column_letter(merged.min_col)}{merged.min_row}"
            end = f"{get_column_letter(merged.max_col)}{merged.max_row}"
            ranges.append({"start": start, "end": end})
        return ranges

    def _build_merged_coord_set(self, worksheet: Worksheet) -> set[str]:
        """Pre-compute a set of every coordinate that falls inside a merged range.

        This makes the per-cell ``is_merged`` check O(1).
        """
        merged_coords: set[str] = set()
        for merged in worksheet.merged_cells.ranges:
            for row in range(merged.min_row, merged.max_row + 1):
                for col in range(merged.min_col, merged.max_col + 1):
                    merged_coords.add(f"{get_column_letter(col)}{row}")
        return merged_coords

    def extract_cells(self, worksheet: Worksheet) -> list[dict[str, Any]]:
        """Extract non-empty cells from the worksheet.

        Empty cells are skipped to keep output sizes manageable; coordinates
        and merged-cell relationships are preserved.
        """
        merged_coords = self._build_merged_coord_set(worksheet)
        cells: list[dict[str, Any]] = []

        # Iterate using openpyxl's row iterator — efficient and predictable.
        for row in worksheet.iter_rows():
            for cell in row:
                value = value_to_string(cell.value)
                is_merged = cell.coordinate in merged_coords
                if value is None and not is_merged:
                    # Skip purely empty, non-merged cells.
                    continue
                cells.append(
                    {
                        "row": cell.row,
                        "column": cell.column,
                        "coordinate": cell.coordinate,
                        "value": value,
                        "is_merged": is_merged,
                    }
                )

        return cells

    def extract_sheet(self, worksheet: Worksheet) -> dict[str, Any]:
        """Convenience: extract all sheet structures into a single dict."""
        max_rows, max_columns = self.extract_dimensions(worksheet)
        merged_ranges = self.extract_merged_ranges(worksheet)
        cells = self.extract_cells(worksheet)
        logger.info(
            "Parsed sheet '%s': %d cells, %d merged ranges, %dx%d",
            worksheet.title,
            len(cells),
            len(merged_ranges),
            max_rows,
            max_columns,
        )
        return {
            "sheet_name": worksheet.title,
            "max_rows": max_rows,
            "max_columns": max_columns,
            "merged_ranges": merged_ranges,
            "cells": cells,
        }
