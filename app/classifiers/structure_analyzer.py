"""Structural pattern detector (Phase 2 spec section 22).

The analyzer inspects a parsed sheet (Phase 1 output shape) and emits a flat
dict of boolean / numeric flags. The :class:`RulesEngine` then awards score
to sheet types based on which flags are set.

Design intent:
- Deterministic — same input, same output.
- Cheap — single linear pass over cells; no heavy regex backtracking.
- Explainable — every flag corresponds to a named structural pattern.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

# Detects strings like "E001", "ERR-001", "ERR_002", "W123".
_ERROR_CODE_RE = re.compile(r"\b(?:E|ERR|W|WARN)[-_]?\d{2,5}\b", re.IGNORECASE)

# Detects fragments suggesting a SQL statement. Looks for SELECT...FROM in the
# same cell (cheap proxy that avoids false positives from cells that only
# mention "SELECT" as documentation).
_SQL_STATEMENT_RE = re.compile(r"\bSELECT\b.*\bFROM\b", re.IGNORECASE | re.DOTALL)

# HTTP method tokens that strongly suggest an API spec when they appear as
# whole tokens (not embedded in other words).
_HTTP_METHOD_RE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\b")

# HTTP status codes as whole 3-digit numbers in the 1xx-5xx range.
_HTTP_STATUS_RE = re.compile(r"\b[1-5]\d{2}\b")

# Condition-block markers (Japanese + English).
_CONDITION_TOKENS = (
    "IF", "ELSE", "CASE", "WHEN", "THEN",
    "もし", "条件", "場合",
)


class StructureAnalyzer:
    """Detects layout patterns in a parsed sheet."""

    # Heuristic tunables — all exposed as class attributes for testability.
    MIN_REPEATED_HEADER_ROW_COLS = 3       # header row must have >= N cells
    MIN_REPEATED_DATA_ROWS = 3             # need >= N data rows beneath header
    MIN_FORM_LABEL_ROWS = 4                # how many label/value rows constitute a form
    MIN_ERROR_CODES = 2                    # need >= N codes to call it an error sheet
    MIN_HTTP_HITS = 3                      # need >= N HTTP tokens for api flag

    def analyze_layout(self, sheet_data: dict[str, Any]) -> dict[str, Any]:
        """Run all structural detections and return a flag dict."""
        cells = sheet_data.get("cells", []) or []
        if not cells:
            return self._empty_result()

        text_cells = [c for c in cells if isinstance(c.get("value"), str) and c["value"]]
        combined_text = "\n".join(c["value"] for c in text_cells)

        return {
            "cell_count": len(cells),
            "non_empty_text_cells": len(text_cells),
            "has_table_structure": self._detect_table_structure(text_cells),
            "has_form_label_layout": self._detect_form_label_layout(text_cells),
            "has_error_code_pattern": self._detect_error_codes(combined_text),
            "has_condition_blocks": self._detect_condition_blocks(combined_text),
            "has_sql_statement": self._detect_sql_statement(text_cells),
            "has_http_artifacts": self._detect_http_artifacts(combined_text),
        }

    # ------------------------------------------------------------------
    # Detection helpers
    # ------------------------------------------------------------------

    def _empty_result(self) -> dict[str, Any]:
        return {
            "cell_count": 0,
            "non_empty_text_cells": 0,
            "has_table_structure": False,
            "has_form_label_layout": False,
            "has_error_code_pattern": False,
            "has_condition_blocks": False,
            "has_sql_statement": False,
            "has_http_artifacts": False,
        }

    def _detect_table_structure(self, text_cells: list[dict[str, Any]]) -> bool:
        """Heuristic: a wide header row with several densely populated rows below.

        We bucket cells by row, find the widest row, and confirm that several
        rows beneath it have similar (>= 50%) width. This catches both
        ``list_definition`` and ``field_mapping`` layouts.
        """
        rows_by_idx: dict[int, set[int]] = {}
        for c in text_cells:
            rows_by_idx.setdefault(int(c["row"]), set()).add(int(c["column"]))

        if not rows_by_idx:
            return False

        sorted_rows = sorted(rows_by_idx.items(), key=lambda kv: kv[0])
        # Find a candidate header row: among the first 10 rows, the widest one.
        candidate_rows = sorted_rows[:10]
        header_row_idx, header_cols = max(
            candidate_rows, key=lambda kv: len(kv[1]), default=(None, set()),
        )
        if header_row_idx is None or len(header_cols) < self.MIN_REPEATED_HEADER_ROW_COLS:
            return False

        threshold = max(2, len(header_cols) // 2)
        wide_rows_below = sum(
            1
            for row_idx, cols in sorted_rows
            if row_idx > header_row_idx and len(cols) >= threshold
        )
        return wide_rows_below >= self.MIN_REPEATED_DATA_ROWS

    def _detect_form_label_layout(self, text_cells: list[dict[str, Any]]) -> bool:
        """Heuristic: many rows have content in a small left column and elsewhere.

        Form designs typically place a label in column A or B and the
        corresponding input/note further right. We require at least
        ``MIN_FORM_LABEL_ROWS`` rows that match this pattern.
        """
        cols_per_row: dict[int, list[int]] = {}
        for c in text_cells:
            cols_per_row.setdefault(int(c["row"]), []).append(int(c["column"]))

        if not cols_per_row:
            return False

        label_rows = 0
        for cols in cols_per_row.values():
            cols_sorted = sorted(cols)
            # "label on left, value to the right" — leftmost col <=3 and at
            # least one other col further right.
            if cols_sorted[0] <= 3 and any(c > cols_sorted[0] for c in cols_sorted[1:]):
                label_rows += 1
        return label_rows >= self.MIN_FORM_LABEL_ROWS

    def _detect_error_codes(self, text: str) -> bool:
        if not text:
            return False
        return len(_ERROR_CODE_RE.findall(text)) >= self.MIN_ERROR_CODES

    def _detect_condition_blocks(self, text: str) -> bool:
        if not text:
            return False
        upper = text.upper()
        hits = sum(upper.count(tok) for tok in _CONDITION_TOKENS)
        return hits >= 3

    def _detect_sql_statement(self, text_cells: list[dict[str, Any]]) -> bool:
        # Look per-cell so we don't match SELECT in cell A and FROM in cell Z.
        for cell in text_cells:
            value = cell.get("value", "")
            if _SQL_STATEMENT_RE.search(value):
                return True
        return False

    def _detect_http_artifacts(self, text: str) -> bool:
        if not text:
            return False
        method_hits = len(_HTTP_METHOD_RE.findall(text))
        status_hits = len(_HTTP_STATUS_RE.findall(text))
        # Either many HTTP method tokens, or a mix of methods + status codes.
        if method_hits >= self.MIN_HTTP_HITS:
            return True
        return method_hits >= 1 and status_hits >= 2

    # Useful for callers that want raw stats (currently unused by rules).
    def column_density(self, sheet_data: dict[str, Any]) -> Counter[int]:
        """Return a Counter mapping column index → number of populated cells."""
        counter: Counter[int] = Counter()
        for c in sheet_data.get("cells", []) or []:
            if isinstance(c.get("value"), str) and c["value"]:
                counter[int(c["column"])] += 1
        return counter
