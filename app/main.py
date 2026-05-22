"""FastAPI application entry point."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.classify import router as classify_router
from app.api.upload import router as upload_router
from app.config.settings import configure_logging, settings

configure_logging()
logger = logging.getLogger(__name__)

# Resolve the static directory at import time so tests and the ASGI server
# both serve the same files. Located at app/static/ next to this module.
STATIC_DIR: Path = Path(__file__).resolve().parent / "static"


def create_app() -> FastAPI:
    """Application factory — useful for tests and ASGI servers."""
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "Phase 1 Excel Specification Parser. Accepts .xlsx uploads and "
            "returns deterministic, normalized JSON suitable for downstream "
            "AI processing layers."
        ),
    )

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        """Liveness probe per SDD section 7.2."""
        return {"status": "ok"}

    app.include_router(upload_router, tags=["workbook"])
    app.include_router(classify_router, tags=["classification"])

    @app.get("/output/{filename}", tags=["workbook"])
    def get_output(filename: str) -> JSONResponse:
        """Return a previously generated JSON output file.

        Used by the frontend to preview parsed workbook results. Restricted
        to ``.json`` files inside the configured output directory — path
        traversal attempts are rejected.
        """
        # Reject anything that isn't a plain filename (no separators, no ..).
        if "/" in filename or "\\" in filename or ".." in filename:
            raise HTTPException(status_code=400, detail="Invalid filename.")
        if not filename.endswith(".json"):
            raise HTTPException(status_code=400, detail="Only .json files may be fetched.")

        target = (settings.output_dir / filename).resolve()
        try:
            target.relative_to(settings.output_dir.resolve())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid filename.") from exc

        if not target.is_file():
            raise HTTPException(status_code=404, detail="Output file not found.")

        return FileResponse(target, media_type="application/json")

    @app.get("/classified/{filename}", tags=["classification"])
    def get_classified(filename: str) -> JSONResponse:
        """Return a previously generated classification JSON file."""
        if "/" in filename or "\\" in filename or ".." in filename:
            raise HTTPException(status_code=400, detail="Invalid filename.")
        if not filename.endswith(".json"):
            raise HTTPException(status_code=400, detail="Only .json files may be fetched.")

        classified_dir = (settings.output_dir / "classified").resolve()
        target = (classified_dir / filename).resolve()
        try:
            target.relative_to(classified_dir)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid filename.") from exc

        if not target.is_file():
            raise HTTPException(status_code=404, detail="Classification file not found.")

        return FileResponse(target, media_type="application/json")

    # Mount the static assets. Serving index.html at the site root keeps the
    # frontend self-contained — no build step, no separate web server.
    if STATIC_DIR.is_dir():
        app.mount(
            "/static",
            StaticFiles(directory=STATIC_DIR),
            name="static",
        )

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(STATIC_DIR / "index.html", media_type="text/html")
    else:  # pragma: no cover - defensive
        logger.warning("Static directory not found at %s; UI disabled.", STATIC_DIR)

    logger.info(
        "Application started. upload_dir=%s output_dir=%s",
        settings.upload_dir,
        settings.output_dir,
    )
    return app


app = create_app()
