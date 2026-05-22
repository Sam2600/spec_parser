"""Standardized sheet types (Phase 2 spec section 8).

Kept as plain string constants so they round-trip through JSON without
extra ceremony. ``SheetType`` is a frozen string-valued enum-like container
backed by a plain class so we can use it both as ``SheetType.FORM_DESIGN``
and as a raw string literal in rule definitions.
"""

from __future__ import annotations

from typing import Final


class SheetType:
    """Closed enumeration of standardized sheet types."""

    FORM_DESIGN: Final[str] = "form_design"
    LIST_DEFINITION: Final[str] = "list_definition"
    FIELD_MAPPING: Final[str] = "field_mapping"
    ERROR_DEFINITION: Final[str] = "error_definition"
    REGISTER_LOGIC: Final[str] = "register_logic"
    BUSINESS_FLOW: Final[str] = "business_flow"
    API_DEFINITION: Final[str] = "api_definition"
    SQL_DEFINITION: Final[str] = "sql_definition"
    DOC_CHANGE_HISTORY_SHEET: Final[str] = "doc_change_history_sheet"
    API_LOGIC_FLOW_EXPLANATION_SHEET: Final[str] = "api_logic_flow_explanation_sheet"
    API_STANDARD_SPECIFICATION_SHEET: Final[str] = "api_standard_specification_sheet"
    TABLE_DATA_MAPPING_SPECIFICATION_SHEET: Final[str] = "table_data_mapping_specification_sheet"
    UNKNOWN: Final[str] = "unknown"

    @classmethod
    def all(cls) -> tuple[str, ...]:
        """Return every defined sheet type in declaration order."""
        return (
            cls.FORM_DESIGN,
            cls.LIST_DEFINITION,
            cls.FIELD_MAPPING,
            cls.ERROR_DEFINITION,
            cls.REGISTER_LOGIC,
            cls.BUSINESS_FLOW,
            cls.API_DEFINITION,
            cls.SQL_DEFINITION,
            cls.DOC_CHANGE_HISTORY_SHEET,
            cls.API_LOGIC_FLOW_EXPLANATION_SHEET,
            cls.API_STANDARD_SPECIFICATION_SHEET,
            cls.TABLE_DATA_MAPPING_SPECIFICATION_SHEET,
            cls.UNKNOWN,
        )

    @classmethod
    def is_valid(cls, value: str) -> bool:
        return value in cls.all()


# Human-readable descriptions — surfaced in API docs and the frontend.
SHEET_TYPE_DESCRIPTIONS: Final[dict[str, str]] = {
    SheetType.FORM_DESIGN: "UI / screen layout design",
    SheetType.LIST_DEFINITION: "List or grid column definitions",
    SheetType.FIELD_MAPPING: "Field-to-table column mappings",
    SheetType.ERROR_DEFINITION: "Error codes and validation messages",
    SheetType.REGISTER_LOGIC: "Insert / update / delete processing logic",
    SheetType.BUSINESS_FLOW: "Workflow / business process descriptions",
    SheetType.API_DEFINITION: "API request / response specifications",
    SheetType.SQL_DEFINITION: "SQL statement specifications",
    SheetType.DOC_CHANGE_HISTORY_SHEET: "Document change history / revision log",
    SheetType.API_LOGIC_FLOW_EXPLANATION_SHEET: "API logic / batch processing flow explanation",
    SheetType.API_STANDARD_SPECIFICATION_SHEET: "API standard specification (request/response)",
    SheetType.TABLE_DATA_MAPPING_SPECIFICATION_SHEET: "Table data edit / mapping specification",
    SheetType.UNKNOWN: "Could not be classified",
}
