"""File-related helpers: extension validation, safe filenames, output paths."""

from __future__ import annotations

import re
from pathlib import Path

# Reserved characters and chars that are unsafe in filenames on Windows/Unix.
_UNSAFE_FILENAME_RE = re.compile(r'[\\/:\*\?"<>\|\x00-\x1f]')


def has_allowed_extension(filename: str, allowed: tuple[str, ...]) -> bool:
    """Return True if the filename ends with one of the allowed extensions."""
    if not filename:
        return False
    lower = filename.lower()
    return any(lower.endswith(ext.lower()) for ext in allowed)


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from a filename.

    Falls back to ``upload.xlsx`` if the input is empty or sanitizes to empty.
    """
    base = Path(filename).name  # drop any directory prefix
    cleaned = _UNSAFE_FILENAME_RE.sub("_", base).strip()
    return cleaned or "upload.xlsx"


def build_output_path(output_dir: Path, source_filename: str) -> Path:
    """Generate the JSON output path for a given source workbook filename."""
    stem = Path(source_filename).stem or "workbook"
    safe_stem = _UNSAFE_FILENAME_RE.sub("_", stem)
    return output_dir / f"{safe_stem}.json"
