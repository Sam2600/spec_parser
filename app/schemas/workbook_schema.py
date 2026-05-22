"""Workbook-level Pydantic schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from .sheet_schema import SheetSchema


class WorkbookSchema(BaseModel):
    """Normalized representation of an entire Excel workbook."""

    workbook_name: str = Field(..., description="Original workbook filename")
    sheet_count: int = Field(..., ge=0, description="Number of worksheets")
    sheets: list[SheetSchema] = Field(
        default_factory=list, description="Parsed worksheets"
    )
