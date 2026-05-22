"""Application settings loaded from environment variables."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env file if present
load_dotenv()

# Project root is two parents above this file: app/config/settings.py -> project root
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]


def _resolve_dir(env_value: str, default: str) -> Path:
    """Resolve a directory path relative to the project root if not absolute."""
    raw = env_value or default
    path = Path(raw)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path.mkdir(parents=True, exist_ok=True)
    return path


class Settings:
    """Container for runtime settings.

    Kept intentionally simple — no Pydantic BaseSettings to avoid extra
    dependencies. Phase 1 prefers boring, predictable configuration.
    """

    app_name: str = os.getenv("APP_NAME", "Excel Spec Parser")
    log_level: str = os.getenv("LOG_LEVEL", "INFO").upper()
    upload_dir: Path = _resolve_dir(os.getenv("UPLOAD_DIR", ""), "uploads")
    output_dir: Path = _resolve_dir(os.getenv("OUTPUT_DIR", ""), "output")
    # Default max upload size: 50 MB
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_BYTES", str(50 * 1024 * 1024)))
    allowed_extensions: tuple[str, ...] = (".xlsx",)


settings = Settings()


def configure_logging() -> None:
    """Configure root logger with a simple, consistent format."""
    level = getattr(logging, settings.log_level, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
