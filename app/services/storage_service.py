"""Storage service: orchestrates JSON output paths and writes."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.config.settings import settings
from app.storage.json_storage import write_json
from app.utils.file_helper import build_output_path

logger = logging.getLogger(__name__)


class StorageService:
    """Persists normalized workbook data as JSON files."""

    def __init__(self, output_dir: Path | None = None) -> None:
        self.output_dir = output_dir or settings.output_dir

    def save_json(self, data: dict[str, Any], filename: str) -> Path:
        """Write ``data`` to ``output_dir/<stem>.json`` and return the path.

        ``filename`` may be the original .xlsx filename — only the stem is used.
        """
        path = build_output_path(self.output_dir, filename)
        return write_json(path, data)
