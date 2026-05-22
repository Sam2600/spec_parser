"""Project context service (Phase 2 spec section 10).

Loads, validates, and merges developer-supplied project context with the
Phase 2 defaults. The result is a :class:`ProjectContext` instance suitable
for passing into the classification engine.

Source priority (lowest → highest):

1. :data:`DEFAULT_PROJECT_CONTEXT` from the rule definitions.
2. ``project_context.json`` in the project root (if present).
3. Context passed in-process (e.g. from an API request body).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.config.settings import settings
from app.definitions.classification_rules import DEFAULT_PROJECT_CONTEXT
from app.schemas.project_context_schema import ProjectContext

logger = logging.getLogger(__name__)

CONTEXT_FILENAME = "project_context.json"


class ContextService:
    """Resolves and merges project-context inputs."""

    def __init__(self, context_path: Path | None = None) -> None:
        # ``settings`` does not yet know about context paths — we put the
        # file next to the parser project root, alongside .env.
        from app.config.settings import PROJECT_ROOT  # local import: avoid cycle at import time

        self.context_path = context_path or (PROJECT_ROOT / CONTEXT_FILENAME)

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def load_default(self) -> ProjectContext:
        """Return the baseline default context (always valid)."""
        return ProjectContext.model_validate(DEFAULT_PROJECT_CONTEXT)

    def load_from_disk(self) -> ProjectContext | None:
        """Load context from :attr:`context_path` if it exists.

        Returns ``None`` when the file is missing. Raises ``ValueError`` when
        the file is present but invalid — callers can decide whether to fall
        back or surface the error.
        """
        if not self.context_path.is_file():
            return None
        try:
            raw = json.loads(self.context_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in project context file: {exc}") from exc

        try:
            return ProjectContext.model_validate(raw)
        except Exception as exc:  # pydantic ValidationError or similar
            raise ValueError(f"Invalid project context contents: {exc}") from exc

    def resolve(self, overrides: ProjectContext | dict[str, Any] | None = None) -> ProjectContext:
        """Return the merged context (defaults < disk < overrides)."""
        base = self.load_default()

        on_disk = self.load_from_disk()
        merged = self._merge(base, on_disk) if on_disk is not None else base

        if overrides is None:
            return merged

        if isinstance(overrides, dict):
            overrides_model = ProjectContext.model_validate(overrides)
        else:
            overrides_model = overrides
        return self._merge(merged, overrides_model)

    # ------------------------------------------------------------------
    # Merging
    # ------------------------------------------------------------------

    @staticmethod
    def _merge(base: ProjectContext, override: ProjectContext) -> ProjectContext:
        """Shallow-merge two contexts.

        - ``project_type`` from override wins if it differs from the default.
        - ``terminology`` and ``sheet_hints`` are merged at the key level,
          with override entries winning on key conflicts.
        """
        project_type = override.project_type if override.project_type != "generic" else base.project_type
        terminology = {**base.terminology, **override.terminology}
        sheet_hints = {**base.sheet_hints, **override.sheet_hints}
        return ProjectContext(
            project_type=project_type,
            terminology=terminology,
            sheet_hints=sheet_hints,
        )

    # ------------------------------------------------------------------
    # Convenience
    # ------------------------------------------------------------------

    def save_to_disk(self, context: ProjectContext) -> Path:
        """Persist a context to ``context_path``. Returns the written path."""
        self.context_path.parent.mkdir(parents=True, exist_ok=True)
        self.context_path.write_text(
            json.dumps(context.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("Saved project context to %s", self.context_path)
        return self.context_path


# Lazy module-level singleton — avoids re-reading the file per request while
# still allowing tests to construct fresh instances.
_default_service: ContextService | None = None


def get_context_service() -> ContextService:
    """Return the process-wide default ContextService."""
    global _default_service
    if _default_service is None:
        _default_service = ContextService()
    return _default_service


# Output paths for the classification service live under output/classified/.
def classified_output_dir() -> Path:
    """Return the directory where classification JSON files are written."""
    base = settings.output_dir / "classified"
    base.mkdir(parents=True, exist_ok=True)
    return base
