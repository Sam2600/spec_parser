"""Cell-level Pydantic schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CellSchema(BaseModel):
    """Normalized representation of a single Excel cell."""

    row: int = Field(..., ge=1, description="1-based row index")
    column: int = Field(..., ge=1, description="1-based column index")
    coordinate: str = Field(..., description="Excel coordinate, e.g. 'A1'")
    value: str | None = Field(None, description="Cell value as string, or None if empty")
    is_merged: bool = Field(False, description="True if cell participates in a merged range")


class MergedRangeSchema(BaseModel):
    """Represents a merged cell range with start and end coordinates."""

    start: str = Field(..., description="Top-left coordinate, e.g. 'A1'")
    end: str = Field(..., description="Bottom-right coordinate, e.g. 'D1'")
