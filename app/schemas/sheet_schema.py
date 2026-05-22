"""Sheet-level Pydantic schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from .cell_schema import CellSchema, MergedRangeSchema


class SheetSchema(BaseModel):
    """Normalized representation of a single worksheet."""

    sheet_name: str = Field(..., description="Worksheet title")
    max_rows: int = Field(..., ge=0, description="Highest used row index")
    max_columns: int = Field(..., ge=0, description="Highest used column index")
    merged_ranges: list[MergedRangeSchema] = Field(
        default_factory=list, description="Merged cell ranges"
    )
    cells: list[CellSchema] = Field(
        default_factory=list, description="Non-empty cells in this sheet"
    )
