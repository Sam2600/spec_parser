"""Unit tests for the Phase 2 classification engine."""

from __future__ import annotations

from app.classifiers.keyword_matcher import KeywordMatcher
from app.classifiers.rules_engine import RulesEngine
from app.classifiers.sheet_classifier import SheetClassifier
from app.classifiers.structure_analyzer import StructureAnalyzer
from app.definitions.sheet_types import SheetType
from app.schemas.project_context_schema import ProjectContext


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_sheet(name: str, cells: list[tuple[int, int, str]]) -> dict:
    """Build a Phase 1-style sheet dict from (row, col, value) tuples."""
    return {
        "sheet_name": name,
        "max_rows": max((r for r, _, _ in cells), default=0),
        "max_columns": max((c for _, c, _ in cells), default=0),
        "merged_ranges": [],
        "cells": [
            {
                "row": r,
                "column": c,
                "coordinate": f"col{c}r{r}",
                "value": v,
                "is_merged": False,
            }
            for r, c, v in cells
        ],
    }


def _form_sheet() -> dict:
    """Build a form_design sheet (labels left, inputs right)."""
    cells: list[tuple[int, int, str]] = [
        (1, 1, "Warehouse Master"),
        (2, 1, "ラベル"), (2, 2, "Warehouse ID"), (2, 3, "(input)"),
        (3, 1, "ラベル"), (3, 2, "倉庫名"), (3, 3, "(input)"),
        (4, 1, "ラベル"), (4, 2, "登録日"), (4, 3, "(input)"),
        (5, 1, "ラベル"), (5, 2, "備考"), (5, 3, "(textbox)"),
        (6, 1, "ボタン"), (6, 2, "検索"), (6, 3, "登録"),
        (7, 1, "required"),
    ]
    return _make_sheet("画面設計_倉庫マスタ", cells)


def _list_sheet() -> dict:
    """Build a list_definition sheet (header row + many data rows)."""
    cells = [
        (1, 1, "No."), (1, 2, "項目名"), (1, 3, "型"), (1, 4, "備考"),
        (2, 1, "1"), (2, 2, "倉庫ID"), (2, 3, "VARCHAR"), (2, 4, "PK"),
        (3, 1, "2"), (3, 2, "倉庫名"), (3, 3, "VARCHAR"), (3, 4, ""),
        (4, 1, "3"), (4, 2, "登録日"), (4, 3, "DATE"), (4, 4, ""),
        (5, 1, "4"), (5, 2, "更新日"), (5, 3, "DATE"), (5, 4, ""),
        (6, 1, "5"), (6, 2, "削除フラグ"), (6, 3, "CHAR"), (6, 4, ""),
    ]
    return _make_sheet("項目一覧", cells)


def _error_sheet() -> dict:
    cells = [
        (1, 1, "エラーコード"), (1, 2, "エラーメッセージ"),
        (2, 1, "E001"), (2, 2, "必須項目が未入力です"),
        (3, 1, "E002"), (3, 2, "形式が不正です"),
        (4, 1, "E003"), (4, 2, "登録に失敗しました"),
        (5, 1, "ERR-100"), (5, 2, "サーバエラー"),
    ]
    return _make_sheet("エラー一覧", cells)


def _register_sheet() -> dict:
    cells = [
        (1, 1, "登録処理"),
        (2, 1, "IF 入力チェック OK THEN"),
        (3, 1, "INSERT INTO 仕入先マスタ"),
        (4, 1, "ELSE"),
        (5, 1, "エラーメッセージを表示"),
        (6, 1, "END IF"),
        (7, 1, "UPDATE 仕入先マスタ SET 更新日 = SYSDATE"),
    ]
    return _make_sheet("登録処理", cells)


def _sql_sheet() -> dict:
    cells = [
        (1, 1, "クエリ仕様"),
        (
            2, 1,
            "SELECT id, name FROM warehouse WHERE active = 1 ORDER BY id",
        ),
        (3, 1, "備考: 一覧表示用"),
    ]
    return _make_sheet("SQL仕様", cells)


def _unknown_sheet() -> dict:
    cells = [
        (1, 1, "覚書"),
        (2, 1, "特になし"),
    ]
    return _make_sheet("メモ", cells)


# ---------------------------------------------------------------------------
# KeywordMatcher
# ---------------------------------------------------------------------------


def test_keyword_matcher_counts_occurrences() -> None:
    matcher = KeywordMatcher()
    sheet = _make_sheet("S", [(1, 1, "INSERT INTO t"), (2, 1, "insert into u")])
    counts = matcher.find_keywords(sheet, ["INSERT"], case_insensitive=True)
    assert counts["INSERT"] == 2


def test_keyword_matcher_case_sensitive_default() -> None:
    matcher = KeywordMatcher()
    sheet = _make_sheet("S", [(1, 1, "insert"), (2, 1, "INSERT")])
    counts = matcher.find_keywords(sheet, ["INSERT"], case_insensitive=False)
    assert counts == {"INSERT": 1}


def test_keyword_matcher_skips_non_string_and_empty() -> None:
    matcher = KeywordMatcher()
    sheet = {
        "sheet_name": "S",
        "cells": [
            {"row": 1, "column": 1, "coordinate": "A1", "value": None, "is_merged": False},
            {"row": 1, "column": 2, "coordinate": "B1", "value": "", "is_merged": False},
            {"row": 2, "column": 1, "coordinate": "A2", "value": "hello"},
        ],
    }
    counts = matcher.find_keywords(sheet, ["hello"])
    assert counts == {"hello": 1}


def test_keyword_matcher_name_contains_japanese() -> None:
    matcher = KeywordMatcher()
    matched = matcher.name_contains("画面設計_倉庫マスタ", ["画面", "SQL"])
    assert matched == ["画面"]


# ---------------------------------------------------------------------------
# StructureAnalyzer
# ---------------------------------------------------------------------------


def test_structure_detects_table_structure() -> None:
    analyzer = StructureAnalyzer()
    flags = analyzer.analyze_layout(_list_sheet())
    assert flags["has_table_structure"] is True


def test_structure_detects_form_label_layout() -> None:
    analyzer = StructureAnalyzer()
    flags = analyzer.analyze_layout(_form_sheet())
    assert flags["has_form_label_layout"] is True


def test_structure_detects_error_codes() -> None:
    analyzer = StructureAnalyzer()
    flags = analyzer.analyze_layout(_error_sheet())
    assert flags["has_error_code_pattern"] is True


def test_structure_detects_condition_blocks() -> None:
    analyzer = StructureAnalyzer()
    flags = analyzer.analyze_layout(_register_sheet())
    assert flags["has_condition_blocks"] is True


def test_structure_detects_sql_statement() -> None:
    analyzer = StructureAnalyzer()
    flags = analyzer.analyze_layout(_sql_sheet())
    assert flags["has_sql_statement"] is True


def test_structure_empty_sheet_safe() -> None:
    analyzer = StructureAnalyzer()
    flags = analyzer.analyze_layout({"sheet_name": "empty", "cells": []})
    assert flags["cell_count"] == 0
    assert flags["has_table_structure"] is False
    assert flags["has_form_label_layout"] is False


def test_structure_detects_http_artifacts() -> None:
    analyzer = StructureAnalyzer()
    api_sheet = _make_sheet(
        "API仕様",
        [
            (1, 1, "GET /api/warehouses"),
            (2, 1, "POST /api/warehouses"),
            (3, 1, "PUT /api/warehouses/{id}"),
            (4, 1, "200 OK"),
            (5, 1, "404 Not Found"),
        ],
    )
    flags = analyzer.analyze_layout(api_sheet)
    assert flags["has_http_artifacts"] is True


# ---------------------------------------------------------------------------
# RulesEngine
# ---------------------------------------------------------------------------


def test_rules_engine_returns_hits_for_form_sheet() -> None:
    engine = RulesEngine()
    sheet = _form_sheet()
    flags = StructureAnalyzer().analyze_layout(sheet)
    hits = engine.evaluate(sheet, flags)

    types = {h.sheet_type for h in hits}
    assert SheetType.FORM_DESIGN in types
    # at least one hit must include matched keywords
    assert any(h.matched_keywords for h in hits)


def test_rules_engine_keyword_score_capped() -> None:
    engine = RulesEngine()
    # Many duplicate matches should still be capped at max_score.
    sheet = _make_sheet("S", [(i, 1, "SELECT FROM x") for i in range(1, 30)])
    flags = {}
    hits = engine.evaluate(sheet, flags)
    sql_hits = [h for h in hits if h.name == "contains_sql_keywords"]
    assert sql_hits, "expected SQL keyword hit"
    # max_score for contains_sql_keywords is 35
    assert sql_hits[0].score <= 35


def test_rules_engine_applies_sheet_hints_from_context() -> None:
    engine = RulesEngine()
    ctx = ProjectContext(sheet_hints={"カスタム": SheetType.REGISTER_LOGIC})
    sheet = _make_sheet("カスタム処理", [(1, 1, "x")])
    hits = engine.evaluate(sheet, {}, context=ctx)
    hint_hits = [h for h in hits if h.name.startswith("context_hint_")]
    assert hint_hits and hint_hits[0].sheet_type == SheetType.REGISTER_LOGIC
    assert hint_hits[0].score >= 50  # high-weight signal


def test_rules_engine_ignores_invalid_hint_types() -> None:
    engine = RulesEngine()
    ctx = ProjectContext(sheet_hints={"foo": "not_a_real_type"})
    sheet = _make_sheet("foo bar", [(1, 1, "x")])
    hits = engine.evaluate(sheet, {}, context=ctx)
    assert not [h for h in hits if h.name.startswith("context_hint_")]


# ---------------------------------------------------------------------------
# SheetClassifier
# ---------------------------------------------------------------------------


def test_classify_form_sheet() -> None:
    clf = SheetClassifier()
    result = clf.classify(_form_sheet())
    assert result.sheet_type == SheetType.FORM_DESIGN
    assert result.confidence > 0.45
    assert any(r.sheet_type == SheetType.FORM_DESIGN for r in result.matched_rules)


def test_classify_list_sheet() -> None:
    clf = SheetClassifier()
    result = clf.classify(_list_sheet())
    assert result.sheet_type == SheetType.LIST_DEFINITION


def test_classify_error_sheet() -> None:
    clf = SheetClassifier()
    result = clf.classify(_error_sheet())
    assert result.sheet_type == SheetType.ERROR_DEFINITION
    assert result.confidence >= 0.45


def test_classify_register_sheet() -> None:
    clf = SheetClassifier()
    result = clf.classify(_register_sheet())
    assert result.sheet_type == SheetType.REGISTER_LOGIC


def test_classify_sql_sheet() -> None:
    clf = SheetClassifier()
    result = clf.classify(_sql_sheet())
    assert result.sheet_type == SheetType.SQL_DEFINITION


def test_classify_unknown_when_no_signals() -> None:
    clf = SheetClassifier()
    result = clf.classify(_unknown_sheet())
    assert result.sheet_type == SheetType.UNKNOWN
    # scores_by_type may still hold weak signals — confidence must be low
    assert result.confidence < 0.5


def test_classify_uses_context_hints() -> None:
    clf = SheetClassifier()
    ctx = ProjectContext(sheet_hints={"メモ": SheetType.BUSINESS_FLOW})
    result = clf.classify(_unknown_sheet(), context=ctx)
    assert result.sheet_type == SheetType.BUSINESS_FLOW
    # context-driven score should push us above the unknown threshold
    assert result.score >= 50


def test_classify_confidence_within_bounds() -> None:
    clf = SheetClassifier()
    for sheet in (_form_sheet(), _list_sheet(), _error_sheet(), _unknown_sheet()):
        result = clf.classify(sheet)
        assert 0.0 <= result.confidence <= 1.0
