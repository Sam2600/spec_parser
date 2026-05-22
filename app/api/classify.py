"""Classification API endpoint (Phase 2 spec section 28).

``POST /classify`` accepts either:

- ``{"filename": "warehouse.json"}`` — classify a previously-parsed workbook
  loaded from the configured output directory; or
- ``{"workbook": <normalized workbook JSON>}`` — classify in-line data.

Both forms accept an optional ``context`` object matching
:class:`ProjectContext`. The endpoint returns the full
:class:`ClassificationResult` so the frontend can render results without a
second round-trip.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.definitions.sheet_types import SHEET_TYPE_DESCRIPTIONS, SheetType
from app.schemas.classification_schema import ClassificationResult
from app.schemas.project_context_schema import ProjectContext
from app.services.classification_service import ClassificationService

logger = logging.getLogger(__name__)
router = APIRouter()


class ClassifyRequest(BaseModel):
    """Request body for ``POST /classify``."""

    filename: str | None = Field(
        default=None,
        description="Name of a workbook JSON file in the output directory.",
    )
    workbook: dict[str, Any] | None = Field(
        default=None,
        description="Inline normalized workbook JSON (alternative to filename).",
    )
    context: ProjectContext | None = Field(
        default=None,
        description="Optional developer context to bias classification.",
    )
    save: bool = Field(
        default=True,
        description="When true, persist the classification JSON to disk.",
    )


class ClassifyResponse(BaseModel):
    """Response body for ``POST /classify``."""

    workbook_name: str
    sheet_count: int
    output_file: str | None = Field(
        None,
        description="Path of the saved classification JSON, or null when save=false.",
    )
    result: ClassificationResult


@router.post("/classify", status_code=status.HTTP_200_OK, response_model=ClassifyResponse)
def classify_workbook(req: ClassifyRequest) -> ClassifyResponse:
    """Classify each sheet in a normalized workbook."""
    if not req.filename and req.workbook is None:
        raise HTTPException(
            status_code=400,
            detail="Provide either 'filename' or 'workbook' in the request body.",
        )
    if req.filename and req.workbook is not None:
        raise HTTPException(
            status_code=400,
            detail="Provide only one of 'filename' or 'workbook', not both.",
        )

    service = ClassificationService()

    try:
        if req.filename:
            outcome = service.classify_from_filename(
                req.filename, context=req.context, save=req.save,
            )
        else:
            outcome = service.classify_workbook(
                req.workbook or {}, context=req.context, save=req.save,
            )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Classification failed")
        raise HTTPException(status_code=500, detail="Classification failed.") from exc

    return ClassifyResponse(
        workbook_name=outcome.workbook_name,
        sheet_count=outcome.sheet_count,
        output_file=outcome.output_file.as_posix() if str(outcome.output_file) else None,
        result=outcome.result,
    )


@router.get("/sheet-types", status_code=status.HTTP_200_OK)
def list_sheet_types() -> dict[str, Any]:
    """List the standardized sheet types and their descriptions."""
    return {
        "sheet_types": [
            {"type": t, "description": SHEET_TYPE_DESCRIPTIONS.get(t, "")}
            for t in SheetType.all()
        ]
    }
