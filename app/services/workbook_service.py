"""Workbook service: orchestrates parsing, normalization, and storage.

This is the single entry point used by the API layer.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from app.parsers.sheet_parser import SheetParser
from app.parsers.workbook_parser import WorkbookParser
from app.schemas.workbook_schema import WorkbookSchema
from app.services.normalize_service import NormalizeService
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)


@dataclass
class ProcessResult:
    """Result of processing a workbook end-to-end."""

    workbook_name: str
    sheet_count: int
    output_file: Path


class WorkbookService:
    """Coordinates the full Excel → JSON pipeline."""

    def __init__(
        self,
        workbook_parser: WorkbookParser | None = None,
        sheet_parser: SheetParser | None = None,
        normalize_service: NormalizeService | None = None,
        storage_service: StorageService | None = None,
    ) -> None:
        # All collaborators are injectable for tests; defaults give a
        # zero-config experience for the API layer.
        self.workbook_parser = workbook_parser or WorkbookParser()
        self.sheet_parser = sheet_parser or SheetParser()
        self.normalize_service = normalize_service or NormalizeService()
        self.storage_service = storage_service or StorageService()

    def process_workbook(self, file_path: str | Path) -> ProcessResult:
        """Run the full pipeline for one workbook and write JSON output."""
        path = Path(file_path)
        self.workbook_parser.load_workbook(path)
        metadata = self.workbook_parser.get_workbook_metadata()
        logger.info(
            "Workbook '%s' loaded with %d sheets",
            metadata["workbook_name"],
            metadata["sheet_count"],
        )

        normalized_sheets = []
        for sheet_name in metadata["sheet_names"]:
            worksheet = self.workbook_parser.workbook[sheet_name]
            raw_sheet = self.sheet_parser.extract_sheet(worksheet)
            normalized_sheets.append(self.normalize_service.normalize_sheet(raw_sheet))

        workbook_dict = {
            "workbook_name": metadata["workbook_name"],
            "sheet_count": metadata["sheet_count"],
            "sheets": normalized_sheets,
        }

        # Validate the output structure before persisting — this is the
        # contract for downstream AI layers (Phase 2+).
        validated = WorkbookSchema.model_validate(workbook_dict)
        output_path = self.storage_service.save_json(
            validated.model_dump(mode="json"),
            metadata["workbook_name"],
        )

        return ProcessResult(
            workbook_name=metadata["workbook_name"],
            sheet_count=metadata["sheet_count"],
            output_file=output_path,
        )
