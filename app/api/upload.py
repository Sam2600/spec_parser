"""Upload API endpoint.

Implements ``POST /upload`` per SDD section 7.1.
"""

from __future__ import annotations

import logging
from pathlib import Path
from zipfile import BadZipFile

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from openpyxl.utils.exceptions import InvalidFileException

from app.config.settings import settings
from app.services.workbook_service import WorkbookService
from app.utils.file_helper import has_allowed_extension, sanitize_filename

logger = logging.getLogger(__name__)
router = APIRouter()

# Read in 1 MB chunks while enforcing the configured max size.
_CHUNK_SIZE = 1024 * 1024


@router.post("/upload", status_code=status.HTTP_200_OK)
async def upload_workbook(file: UploadFile = File(...)) -> dict[str, object]:
    """Accept an .xlsx upload, parse it, and return summary metadata."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    if not has_allowed_extension(file.filename, settings.allowed_extensions):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(settings.allowed_extensions)}",
        )

    safe_name = sanitize_filename(file.filename)
    dest_path = settings.upload_dir / safe_name

    try:
        await _save_upload(file, dest_path)
    except HTTPException:
        raise
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to save uploaded file: %s", safe_name)
        raise HTTPException(status_code=500, detail="Failed to save uploaded file.") from exc

    service = WorkbookService()
    try:
        result = service.process_workbook(dest_path)
    except (InvalidFileException, BadZipFile) as exc:
        logger.warning("Invalid workbook uploaded (%s): %s", safe_name, exc)
        raise HTTPException(status_code=400, detail="Corrupted or invalid Excel file.") from exc
    except FileNotFoundError as exc:
        logger.error("Missing workbook after save: %s", dest_path)
        raise HTTPException(status_code=500, detail="Uploaded file not found.") from exc
    except ValueError as exc:
        # Empty workbook or validation failure surfaces as a 400.
        logger.warning("Workbook validation failed (%s): %s", safe_name, exc)
        raise HTTPException(status_code=400, detail=f"Invalid workbook contents: {exc}") from exc
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Unexpected error processing workbook: %s", safe_name)
        raise HTTPException(status_code=500, detail="Failed to process workbook.") from exc

    return {
        "workbook_name": result.workbook_name,
        "sheet_count": result.sheet_count,
        "output_file": str(result.output_file.as_posix()),
    }


async def _save_upload(file: UploadFile, dest_path: Path) -> None:
    """Stream upload to disk while enforcing the max-size limit."""
    total = 0
    max_bytes = settings.max_upload_bytes
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    with dest_path.open("wb") as out_f:
        while True:
            chunk = await file.read(_CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                # Stop writing, drop the partial file, return 413.
                out_f.close()
                dest_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds maximum allowed size of {max_bytes} bytes.",
                )
            out_f.write(chunk)

    if total == 0:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    logger.info("Saved upload '%s' (%d bytes) to %s", file.filename, total, dest_path)
