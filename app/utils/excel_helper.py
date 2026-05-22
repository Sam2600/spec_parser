"""Helpers for converting Excel values into normalized JSON-safe strings."""

from __future__ import annotations

import datetime as dt
from typing import Any


def value_to_string(value: Any) -> str | None:
    """Convert an openpyxl cell value to a normalized string (or None).

    Rules:
    - None / "" -> None
    - datetime / date / time -> ISO 8601 string
    - bool -> "true"/"false" (matches JSON conventions)
    - int -> stringified without decimal noise
    - float -> stringified, dropping trailing ".0" for whole numbers
    - Everything else -> str() with surrounding whitespace trimmed
    """
    if value is None:
        return None

    if isinstance(value, bool):
        # Important: check bool before int, since bool is a subclass of int.
        return "true" if value else "false"

    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()

    if isinstance(value, int):
        return str(value)

    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return repr(value) if abs(value) < 1e-4 else f"{value:g}"

    text = str(value).strip()
    return text if text else None
