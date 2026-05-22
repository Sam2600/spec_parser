"""Pydantic schema for developer-supplied project context (Phase 2 spec section 10)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.definitions.sheet_types import SheetType


class ProjectContext(BaseModel):
    """Project-specific hints that bias classification.

    All fields are optional — an empty context is valid and falls back to
    Phase 2 defaults. ``sheet_hints`` is the highest-signal input: a direct
    substring → sheet_type override the engine treats with high weight.
    """

    project_type: str = Field(
        default="generic",
        description="Free-form project label (e.g. 'WMS', 'EC', 'banking')",
    )
    terminology: dict[str, str] = Field(
        default_factory=dict,
        description="Japanese → English (or any pair) glossary for the project",
    )
    sheet_hints: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Map of substring → standardized sheet_type. When a sheet name "
            "contains the substring, that type receives a large bonus score."
        ),
    )

    def validated_hints(self) -> dict[str, str]:
        """Return ``sheet_hints`` filtered to known sheet types only.

        Unknown types are silently dropped — Phase 2 prefers degraded
        behavior over failing the whole request because of one typo.
        """
        return {k: v for k, v in self.sheet_hints.items() if SheetType.is_valid(v)}
