"""Classification service: orchestrates the Phase 2 pipeline.

Inputs:
- A normalized workbook (already produced by Phase 1) — either as a dict or
  loaded from the configured output directory by filename.
- An optional :class:`ProjectContext` to bias classification.

Outputs:
- A :class:`ClassificationResult` written to ``output/classified/<name>.json``.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.classifiers.sheet_classifier import SheetClassifier
from app.config.settings import settings
from app.schemas.classification_schema import (
    ClassificationResult,
    ClassifiedSheet,
)
from app.schemas.project_context_schema import ProjectContext
from app.services.context_service import (
    ContextService,
    classified_output_dir,
    get_context_service,
)
from app.storage.json_storage import write_json
from app.utils.file_helper import build_output_path

logger = logging.getLogger(__name__)


@dataclass
class ClassificationOutcome:
    """Summary returned from the classification pipeline."""

    workbook_name: str
    sheet_count: int
    output_file: Path
    result: ClassificationResult


class ClassificationService:
    """End-to-end Phase 2 pipeline coordinator."""

    def __init__(
        self,
        sheet_classifier: SheetClassifier | None = None,
        context_service: ContextService | None = None,
        output_dir: Path | None = None,
    ) -> None:
        self.sheet_classifier = sheet_classifier or SheetClassifier()
        self.context_service = context_service or get_context_service()
        # ``output_dir`` is resolved lazily so tests can monkeypatch
        # ``settings.output_dir`` after constructing the service.
        self._output_dir_override = output_dir

    # ------------------------------------------------------------------
    # Loaders
    # ------------------------------------------------------------------

    def load_workbook_json(self, filename: str) -> dict[str, Any]:
        """Load a previously-parsed workbook JSON by filename from ``output/``.

        ``filename`` may be ``warehouse.json`` or ``warehouse`` (extension
        is appended automatically). Path traversal is rejected.
        """
        if not filename:
            raise ValueError("filename is required")
        if "/" in filename or "\\" in filename or ".." in filename:
            raise ValueError("Invalid filename — path separators are not allowed.")

        name = filename if filename.endswith(".json") else f"{filename}.json"
        path = (settings.output_dir / name).resolve()
        try:
            path.relative_to(settings.output_dir.resolve())
        except ValueError as exc:
            raise ValueError("Invalid filename — escapes output directory.") from exc

        if not path.is_file():
            raise FileNotFoundError(f"Workbook JSON not found: {name}")

        return json.loads(path.read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # Classification entry points
    # ------------------------------------------------------------------

    def classify_workbook(
        self,
        workbook_json: dict[str, Any],
        context: ProjectContext | dict[str, Any] | None = None,
        *,
        save: bool = True,
    ) -> ClassificationOutcome:
        """Classify every sheet in a normalized workbook dict."""
        workbook_name = str(workbook_json.get("workbook_name") or "workbook")
        sheets = workbook_json.get("sheets") or []
        if not isinstance(sheets, list):
            raise ValueError("workbook_json.sheets must be a list")

        resolved_context = self.context_service.resolve(context)
        logger.info(
            "Classifying workbook '%s' (%d sheets) with project_type=%s",
            workbook_name, len(sheets), resolved_context.project_type,
        )

        classified: list[ClassifiedSheet] = []
        for sheet in sheets:
            if not isinstance(sheet, dict):
                logger.warning("Skipping non-dict sheet entry in workbook '%s'", workbook_name)
                continue
            classified.append(self.sheet_classifier.classify(sheet, resolved_context))

        result = ClassificationResult(
            workbook_name=workbook_name,
            sheet_count=len(classified),
            classified_sheets=classified,
        )

        output_path = Path()
        if save:
            output_path = self._save_result(result)

        return ClassificationOutcome(
            workbook_name=workbook_name,
            sheet_count=len(classified),
            output_file=output_path,
            result=result,
        )

    def classify_from_filename(
        self,
        filename: str,
        context: ProjectContext | dict[str, Any] | None = None,
        *,
        save: bool = True,
    ) -> ClassificationOutcome:
        """Convenience: load workbook JSON from disk and classify it."""
        workbook_json = self.load_workbook_json(filename)
        return self.classify_workbook(workbook_json, context=context, save=save)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _save_result(self, result: ClassificationResult) -> Path:
        output_dir = self._output_dir_override or classified_output_dir()
        output_dir.mkdir(parents=True, exist_ok=True)
        target = build_output_path(output_dir, result.workbook_name)
        return write_json(target, result.model_dump(mode="json"))
