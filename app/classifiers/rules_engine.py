"""Rules engine (Phase 2 spec section 20).

Evaluates the three declarative rule families against a single sheet
(plus its precomputed structure flags) and emits a flat list of rule hits.

The engine *only* aggregates evidence — it does not pick a winning type.
That responsibility belongs to :class:`SheetClassifier`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from app.classifiers.keyword_matcher import KeywordMatcher
from app.definitions.classification_rules import (
    KEYWORD_RULES,
    SHEET_NAME_RULES,
    STRUCTURE_RULES,
    KeywordRule,
    SheetNameRule,
    StructureRule,
)
from app.schemas.project_context_schema import ProjectContext

logger = logging.getLogger(__name__)

# Per spec section 9, sheet_hints from the developer context carry "High"
# weight — second only to a perfect sheet-name match.
SHEET_HINT_SCORE = 60


@dataclass
class RuleHit:
    """One contribution toward a sheet's type score."""

    name: str
    sheet_type: str
    score: int
    matched_keywords: list[str] = field(default_factory=list)


class RulesEngine:
    """Aggregates evidence from name / keyword / structure rules + context."""

    def __init__(
        self,
        keyword_matcher: KeywordMatcher | None = None,
        sheet_name_rules: list[SheetNameRule] | None = None,
        keyword_rules: list[KeywordRule] | None = None,
        structure_rules: list[StructureRule] | None = None,
    ) -> None:
        self.keyword_matcher = keyword_matcher or KeywordMatcher()
        self.sheet_name_rules = sheet_name_rules if sheet_name_rules is not None else SHEET_NAME_RULES
        self.keyword_rules = keyword_rules if keyword_rules is not None else KEYWORD_RULES
        self.structure_rules = structure_rules if structure_rules is not None else STRUCTURE_RULES

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def evaluate(
        self,
        sheet_data: dict[str, Any],
        structure_flags: dict[str, Any],
        context: ProjectContext | None = None,
    ) -> list[RuleHit]:
        """Return all rule hits for one sheet."""
        sheet_name = sheet_data.get("sheet_name", "") or ""
        hits: list[RuleHit] = []

        hits.extend(self._evaluate_sheet_name_rules(sheet_name))
        hits.extend(self._evaluate_keyword_rules(sheet_data))
        hits.extend(self._evaluate_structure_rules(structure_flags))
        if context is not None:
            hits.extend(self._evaluate_sheet_hints(sheet_name, context))

        return hits

    # ------------------------------------------------------------------
    # Rule families
    # ------------------------------------------------------------------

    def _evaluate_sheet_name_rules(self, sheet_name: str) -> list[RuleHit]:
        hits: list[RuleHit] = []
        for rule in self.sheet_name_rules:
            matched = self.keyword_matcher.name_contains(sheet_name, rule["keywords"])
            if matched:
                hits.append(
                    RuleHit(
                        name=rule["name"],
                        sheet_type=rule["sheet_type"],
                        score=int(rule["score"]),
                        matched_keywords=matched,
                    )
                )
        return hits

    def _evaluate_keyword_rules(self, sheet_data: dict[str, Any]) -> list[RuleHit]:
        hits: list[RuleHit] = []
        for rule in self.keyword_rules:
            counts = self.keyword_matcher.find_keywords(
                sheet_data,
                rule["keywords"],
                case_insensitive=bool(rule.get("case_insensitive", False)),
            )
            if not counts:
                continue

            total_matches = sum(counts.values())
            raw_score = total_matches * int(rule["score_per_match"])
            capped_score = min(raw_score, int(rule["max_score"]))
            hits.append(
                RuleHit(
                    name=rule["name"],
                    sheet_type=rule["sheet_type"],
                    score=capped_score,
                    matched_keywords=sorted(counts.keys()),
                )
            )
        return hits

    def _evaluate_structure_rules(
        self, structure_flags: dict[str, Any]
    ) -> list[RuleHit]:
        hits: list[RuleHit] = []
        for rule in self.structure_rules:
            if structure_flags.get(rule["pattern"]):
                hits.append(
                    RuleHit(
                        name=rule["name"],
                        sheet_type=rule["sheet_type"],
                        score=int(rule["score"]),
                        matched_keywords=[rule["pattern"]],
                    )
                )
        return hits

    def _evaluate_sheet_hints(
        self, sheet_name: str, context: ProjectContext
    ) -> list[RuleHit]:
        """Apply developer-supplied ``sheet_hints`` as high-weight signals."""
        hits: list[RuleHit] = []
        hints = context.validated_hints()
        if not hints or not sheet_name:
            return hits

        lowered = sheet_name.lower()
        for substring, target_type in hints.items():
            if not substring:
                continue
            if substring.lower() in lowered:
                hits.append(
                    RuleHit(
                        name=f"context_hint_{substring}",
                        sheet_type=target_type,
                        score=SHEET_HINT_SCORE,
                        matched_keywords=[substring],
                    )
                )
        return hits
