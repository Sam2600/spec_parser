"""Keyword matcher (Phase 2 spec section 21).

Pure substring matching over a sheet's cell text. The matcher itself does
not own rules — it is invoked by :class:`RulesEngine`, which feeds it
keyword lists from the declarative rule sets.
"""

from __future__ import annotations

from typing import Any, Iterable


class KeywordMatcher:
    """Scan cell text for keywords and count occurrences."""

    def get_sheet_text(self, sheet_data: dict[str, Any]) -> str:
        """Concatenate all cell values into a single newline-separated string.

        Empty / None values are skipped. The result is *not* lowercased;
        callers requesting case-insensitive matches should do that themselves
        on a per-rule basis (some rules — e.g. Japanese keywords — must stay
        case-sensitive even when other rules don't care).
        """
        parts: list[str] = []
        for cell in sheet_data.get("cells", []):
            value = cell.get("value")
            if isinstance(value, str) and value:
                parts.append(value)
        return "\n".join(parts)

    def find_keywords(
        self,
        sheet_data: dict[str, Any],
        keywords: Iterable[str],
        *,
        case_insensitive: bool = False,
    ) -> dict[str, int]:
        """Return ``{keyword: occurrence_count}`` (zero-counts excluded).

        ``case_insensitive`` only affects ASCII letters — Japanese characters
        have no case to fold, so the option is safe to enable globally.
        """
        text = self.get_sheet_text(sheet_data)
        if case_insensitive:
            haystack = text.lower()
            needles = [(kw, kw.lower()) for kw in keywords]
        else:
            haystack = text
            needles = [(kw, kw) for kw in keywords]

        counts: dict[str, int] = {}
        for original, needle in needles:
            if not needle:
                continue
            occurrences = haystack.count(needle)
            if occurrences > 0:
                counts[original] = occurrences
        return counts

    def name_contains(
        self,
        sheet_name: str,
        keywords: Iterable[str],
    ) -> list[str]:
        """Return the subset of ``keywords`` that appear in ``sheet_name``.

        Case-insensitive by default — sheet names commonly mix English (SQL,
        API) and Japanese, and a substring match shouldn't depend on case.
        """
        name = sheet_name or ""
        name_lower = name.lower()
        return [kw for kw in keywords if kw and kw.lower() in name_lower]
