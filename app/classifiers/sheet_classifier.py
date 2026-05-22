"""Sheet classifier (Phase 2 spec sections 15, 17, 18, 19).

Pulls together the rules engine + structure analyzer, aggregates rule hits
into per-type scores, picks a winning type, and produces a normalized
:class:`ClassifiedSheet`.

Scoring strategy (spec section 17):
- Sum the scores of every rule hit that supports a given type.
- The type with the highest total wins.
- Confidence is the winning score normalized against a target ceiling
  (:attr:`CONFIDENCE_CEILING`). Values clamp into ``[0.0, 1.0]``.
- If the winning score is below :attr:`MIN_CONFIDENT_SCORE`, the sheet is
  marked ``unknown`` (spec section 18, 24 — "never force classifications").
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any

from app.classifiers.rules_engine import RuleHit, RulesEngine
from app.classifiers.structure_analyzer import StructureAnalyzer
from app.definitions.sheet_types import SheetType
from app.schemas.classification_schema import (
    ClassifiedSheet,
    MatchedRule,
    TypeScore,
)
from app.schemas.project_context_schema import ProjectContext

logger = logging.getLogger(__name__)


class SheetClassifier:
    """Coordinates structural + rule signals into a final classification."""

    # Threshold below which we refuse to commit to a type.
    MIN_CONFIDENT_SCORE: int = 50

    # Score that maps to confidence 1.0. Picked so that a clear-cut sheet
    # (strong name match + structural hit + several keyword hits) saturates
    # the confidence scale.
    CONFIDENCE_CEILING: int = 110

    def __init__(
        self,
        rules_engine: RulesEngine | None = None,
        structure_analyzer: StructureAnalyzer | None = None,
    ) -> None:
        self.rules_engine = rules_engine or RulesEngine()
        self.structure_analyzer = structure_analyzer or StructureAnalyzer()

    def classify(
        self,
        sheet_data: dict[str, Any],
        context: ProjectContext | None = None,
    ) -> ClassifiedSheet:
        """Classify a single sheet (Phase 1 normalized form)."""
        sheet_name = (sheet_data.get("sheet_name") or "").strip()

        structure_flags = self.structure_analyzer.analyze_layout(sheet_data)
        hits = self.rules_engine.evaluate(sheet_data, structure_flags, context)

        scores_by_type = self._aggregate_scores(hits)
        winning_type, winning_score = self._pick_winner(scores_by_type)

        if winning_score < self.MIN_CONFIDENT_SCORE:
            logger.info(
                "Sheet '%s' below confidence threshold (score=%d) — marking unknown.",
                sheet_name, winning_score,
            )
            chosen_type = SheetType.UNKNOWN
            chosen_score = winning_score
            matched = []  # do not credit rules to the unknown bucket
        else:
            chosen_type = winning_type
            chosen_score = winning_score
            matched = [h for h in hits if h.sheet_type == winning_type]
            logger.info(
                "Sheet '%s' classified as '%s' (score=%d, %d matched rules)",
                sheet_name, chosen_type, chosen_score, len(matched),
            )

        confidence = self._score_to_confidence(chosen_score)

        return ClassifiedSheet(
            sheet_name=sheet_name,
            sheet_type=chosen_type,
            confidence=confidence,
            score=chosen_score,
            matched_rules=[self._to_matched_rule(h) for h in matched],
            scores_by_type=self._to_type_scores(scores_by_type),
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _aggregate_scores(hits: list[RuleHit]) -> dict[str, int]:
        totals: dict[str, int] = defaultdict(int)
        for hit in hits:
            totals[hit.sheet_type] += hit.score
        return dict(totals)

    @staticmethod
    def _pick_winner(scores_by_type: dict[str, int]) -> tuple[str, int]:
        if not scores_by_type:
            return SheetType.UNKNOWN, 0
        # Sort by score desc, then by sheet_type name asc — deterministic
        # ordering matters for tests and for downstream caching.
        winner = max(scores_by_type.items(), key=lambda kv: (kv[1], -ord(kv[0][0])))
        return winner[0], winner[1]

    def _score_to_confidence(self, score: int) -> float:
        if score <= 0:
            return 0.0
        ratio = score / float(self.CONFIDENCE_CEILING)
        if ratio < 0.0:
            return 0.0
        if ratio > 1.0:
            return 1.0
        # Round to 4 decimals — enough precision for UI display while
        # avoiding noisy JSON diffs.
        return round(ratio, 4)

    @staticmethod
    def _to_matched_rule(hit: RuleHit) -> MatchedRule:
        return MatchedRule(
            name=hit.name,
            sheet_type=hit.sheet_type,
            score=hit.score,
            matched_keywords=list(hit.matched_keywords),
        )

    @staticmethod
    def _to_type_scores(scores_by_type: dict[str, int]) -> list[TypeScore]:
        # Sorted by score desc for predictable UI rendering and easier diffing.
        items = sorted(scores_by_type.items(), key=lambda kv: (-kv[1], kv[0]))
        return [TypeScore(sheet_type=t, score=s) for t, s in items]
