"""Pydantic schemas for sheet classification output (Phase 2 spec section 23)."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.definitions.sheet_types import SheetType


class MatchedRule(BaseModel):
    """A single rule that contributed score to a sheet's classification."""

    name: str = Field(..., description="Rule identifier")
    sheet_type: str = Field(..., description="Sheet type this rule supports")
    score: int = Field(..., ge=0, description="Score contributed by this rule")
    # Optional extras for explainability.
    matched_keywords: list[str] = Field(
        default_factory=list,
        description="Keywords or pattern hints that triggered the rule",
    )

    @field_validator("sheet_type")
    @classmethod
    def _validate_type(cls, value: str) -> str:
        if not SheetType.is_valid(value):
            raise ValueError(f"Unknown sheet_type: {value}")
        return value


class TypeScore(BaseModel):
    """Per-type score breakdown for a sheet."""

    sheet_type: str
    score: int = Field(..., ge=0)

    @field_validator("sheet_type")
    @classmethod
    def _validate_type(cls, value: str) -> str:
        if not SheetType.is_valid(value):
            raise ValueError(f"Unknown sheet_type: {value}")
        return value


class ClassifiedSheet(BaseModel):
    """Classification result for a single sheet."""

    sheet_name: str = Field(..., description="Original worksheet title")
    sheet_type: str = Field(..., description="Best-matching standardized type")
    confidence: float = Field(..., ge=0.0, le=1.0, description="0.0–1.0 confidence")
    score: int = Field(..., ge=0, description="Raw winning score")
    matched_rules: list[MatchedRule] = Field(
        default_factory=list,
        description="Rules that contributed to the winning type",
    )
    scores_by_type: list[TypeScore] = Field(
        default_factory=list,
        description="Score breakdown across all candidate types",
    )

    @field_validator("sheet_type")
    @classmethod
    def _validate_type(cls, value: str) -> str:
        if not SheetType.is_valid(value):
            raise ValueError(f"Unknown sheet_type: {value}")
        return value


class ClassificationResult(BaseModel):
    """Top-level classification result for a whole workbook."""

    workbook_name: str = Field(..., description="Source workbook filename")
    sheet_count: int = Field(..., ge=0)
    classified_sheets: list[ClassifiedSheet] = Field(default_factory=list)
