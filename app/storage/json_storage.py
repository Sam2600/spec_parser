"""Low-level JSON storage helpers.

Kept separate from ``StorageService`` so the service can stay focused on
orchestration while this module owns the I/O details (encoding, formatting).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def write_json(path: Path, data: Any) -> Path:
    """Atomically write ``data`` to ``path`` as UTF-8 JSON.

    - ``ensure_ascii=False`` preserves Japanese / non-ASCII characters.
    - Writes to a ``.tmp`` sibling first and renames, so a crash mid-write
      cannot leave a half-written file behind.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")

    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    tmp_path.replace(path)
    logger.info("Wrote JSON output: %s", path)
    return path
