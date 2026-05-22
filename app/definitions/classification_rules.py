"""Declarative classification rule sets (Phase 2 spec sections 12, 13, 16).

Three rule families are defined here, all as plain data so they can be
tweaked, unit-tested, and exported without touching engine code:

- ``SHEET_NAME_RULES``  — substring matches against the worksheet name.
- ``KEYWORD_RULES``     — substring matches against cell text content.
- ``STRUCTURE_RULES``   — named structural patterns produced by the
                           :class:`StructureAnalyzer`.

Plus :data:`DEFAULT_PROJECT_CONTEXT` — the baseline developer-context
input used when the caller does not supply one (spec section 10).
"""

from __future__ import annotations

from typing import Final, TypedDict

from .sheet_types import SheetType


class SheetNameRule(TypedDict):
    """Rule that fires when a substring appears in the worksheet name."""

    name: str
    keywords: list[str]
    sheet_type: str
    score: int


class KeywordRule(TypedDict):
    """Rule that fires when keywords appear inside cell text."""

    name: str
    keywords: list[str]
    sheet_type: str
    # Per-match score (capped — see RulesEngine for cap behavior).
    score_per_match: int
    # Hard ceiling for this rule's contribution per sheet.
    max_score: int
    # Whether matching is case-insensitive (Japanese keywords ignore this).
    case_insensitive: bool


class StructureRule(TypedDict):
    """Rule that fires when a structural pattern flag is present."""

    name: str
    pattern: str  # key inside StructureAnalyzer result
    sheet_type: str
    score: int


# ---------------------------------------------------------------------------
# Sheet-name rules (spec section 12)
# ---------------------------------------------------------------------------

SHEET_NAME_RULES: Final[list[SheetNameRule]] = [
    # form_design
    {
        "name": "sheet_name_contains_screen",
        "keywords": ["画面", "レイアウト", "form", "screen", "layout"],
        "sheet_type": SheetType.FORM_DESIGN,
        "score": 50,
    },
    {
        "name": "sheet_name_contains_field_definition",
        "keywords": ["画面項目", "項目定義", "field definition"],
        "sheet_type": SheetType.FORM_DESIGN,
        "score": 35,
    },
    # list_definition
    {
        "name": "sheet_name_contains_list",
        "keywords": ["一覧", "リスト", "list"],
        "sheet_type": SheetType.LIST_DEFINITION,
        "score": 50,
    },
    # field_mapping
    {
        "name": "sheet_name_contains_table_edit",
        "keywords": ["テーブル編集", "テーブル仕様", "項目マッピング", "mapping"],
        "sheet_type": SheetType.FIELD_MAPPING,
        "score": 45,
    },
    # error_definition
    {
        "name": "sheet_name_contains_error",
        "keywords": ["エラー", "error", "メッセージ", "message"],
        "sheet_type": SheetType.ERROR_DEFINITION,
        "score": 50,
    },
    # register_logic
    {
        "name": "sheet_name_contains_register",
        "keywords": ["登録", "更新", "削除", "確定", "register", "update", "insert"],
        "sheet_type": SheetType.REGISTER_LOGIC,
        "score": 40,
    },
    {
        "name": "sheet_name_contains_event",
        "keywords": ["イベント", "処理", "event", "process"],
        "sheet_type": SheetType.REGISTER_LOGIC,
        "score": 30,
    },
    # business_flow
    {
        "name": "sheet_name_contains_flow",
        "keywords": ["フロー", "業務", "ワークフロー", "flow", "workflow"],
        "sheet_type": SheetType.BUSINESS_FLOW,
        "score": 50,
    },
    # api_definition
    {
        "name": "sheet_name_contains_api",
        "keywords": ["API", "api", "request", "response", "endpoint"],
        "sheet_type": SheetType.API_DEFINITION,
        "score": 50,
    },
    # sql_definition
    {
        "name": "sheet_name_contains_sql",
        "keywords": ["SQL", "sql", "クエリ", "query"],
        "sheet_type": SheetType.SQL_DEFINITION,
        "score": 50,
    },
]


# ---------------------------------------------------------------------------
# Keyword rules (spec section 13)
# ---------------------------------------------------------------------------

KEYWORD_RULES: Final[list[KeywordRule]] = [
    # form_design — UI vocabulary
    {
        "name": "contains_ui_keywords",
        "keywords": [
            "label", "button", "input", "textbox", "checkbox", "radio",
            "dropdown", "required", "placeholder",
            "ラベル", "ボタン", "入力", "テキスト", "チェック", "必須",
            "検索", "クリア", "戻る",
        ],
        "sheet_type": SheetType.FORM_DESIGN,
        "score_per_match": 3,
        "max_score": 30,
        "case_insensitive": True,
    },
    # list_definition — column / table vocabulary
    {
        "name": "contains_list_keywords",
        "keywords": [
            "column", "列", "項目", "カラム", "表示順", "ソート",
            "table header", "no.",
        ],
        "sheet_type": SheetType.LIST_DEFINITION,
        "score_per_match": 3,
        "max_score": 24,
        "case_insensitive": True,
    },
    # field_mapping — DB column references
    {
        "name": "contains_field_mapping_keywords",
        "keywords": [
            "テーブル名", "カラム名", "物理名", "論理名",
            "table name", "column name", "physical", "logical",
            "PK", "FK", "NOT NULL",
        ],
        "sheet_type": SheetType.FIELD_MAPPING,
        "score_per_match": 4,
        "max_score": 32,
        "case_insensitive": True,
    },
    # error_definition — error vocabulary
    {
        "name": "contains_error_keywords",
        "keywords": [
            "error", "message", "ERR", "warning",
            "エラー", "メッセージ", "警告", "エラーコード", "エラーメッセージ",
        ],
        "sheet_type": SheetType.ERROR_DEFINITION,
        "score_per_match": 4,
        "max_score": 32,
        "case_insensitive": True,
    },
    # register_logic — CRUD / control flow vocabulary
    {
        "name": "contains_register_keywords",
        "keywords": [
            "insert", "update", "delete", "merge", "commit", "rollback",
            "if", "else", "case", "when",
            "登録", "更新", "削除", "確定", "条件",
        ],
        "sheet_type": SheetType.REGISTER_LOGIC,
        "score_per_match": 3,
        "max_score": 30,
        "case_insensitive": True,
    },
    # business_flow — process vocabulary
    {
        "name": "contains_flow_keywords",
        "keywords": [
            "flow", "step", "process", "actor", "system", "user",
            "フロー", "ステップ", "業務", "アクター", "利用者",
        ],
        "sheet_type": SheetType.BUSINESS_FLOW,
        "score_per_match": 3,
        "max_score": 24,
        "case_insensitive": True,
    },
    # api_definition
    {
        "name": "contains_api_keywords",
        "keywords": [
            "request", "response", "endpoint", "method", "GET", "POST",
            "PUT", "DELETE", "header", "body", "json", "status code",
            "リクエスト", "レスポンス",
        ],
        "sheet_type": SheetType.API_DEFINITION,
        "score_per_match": 4,
        "max_score": 32,
        "case_insensitive": True,
    },
    # sql_definition
    {
        "name": "contains_sql_keywords",
        "keywords": [
            "SELECT", "FROM", "WHERE", "JOIN", "GROUP BY", "ORDER BY",
            "UNION", "HAVING",
        ],
        "sheet_type": SheetType.SQL_DEFINITION,
        "score_per_match": 5,
        "max_score": 35,
        # SQL keywords are case-insensitive in practice; we want SELECT/select
        # to both count.
        "case_insensitive": True,
    },
]


# ---------------------------------------------------------------------------
# Structure rules (spec section 14)
#
# ``pattern`` references a boolean / truthy key in the StructureAnalyzer's
# output dict. Score is awarded once per sheet when the flag is truthy.
# ---------------------------------------------------------------------------

STRUCTURE_RULES: Final[list[StructureRule]] = [
    # form_design layout: many labels in left column, sparse right side
    {
        "name": "has_form_label_layout",
        "pattern": "has_form_label_layout",
        "sheet_type": SheetType.FORM_DESIGN,
        "score": 20,
    },
    # list_definition layout: repeated header row + many rows
    {
        "name": "has_table_structure",
        "pattern": "has_table_structure",
        "sheet_type": SheetType.LIST_DEFINITION,
        "score": 20,
    },
    {
        "name": "has_table_structure_for_mapping",
        "pattern": "has_table_structure",
        "sheet_type": SheetType.FIELD_MAPPING,
        "score": 15,
    },
    # error_definition: codes like E001, ERR_001 present
    {
        "name": "has_error_code_pattern",
        "pattern": "has_error_code_pattern",
        "sheet_type": SheetType.ERROR_DEFINITION,
        "score": 25,
    },
    # register_logic: conditional / control-flow blocks
    {
        "name": "has_condition_blocks",
        "pattern": "has_condition_blocks",
        "sheet_type": SheetType.REGISTER_LOGIC,
        "score": 15,
    },
    # sql_definition: an actual multi-line SQL statement
    {
        "name": "has_sql_statement",
        "pattern": "has_sql_statement",
        "sheet_type": SheetType.SQL_DEFINITION,
        "score": 25,
    },
    # api_definition: HTTP-style status codes / methods in cells
    {
        "name": "has_http_artifacts",
        "pattern": "has_http_artifacts",
        "sheet_type": SheetType.API_DEFINITION,
        "score": 20,
    },
]


# ---------------------------------------------------------------------------
# Default project context (spec section 10)
# ---------------------------------------------------------------------------

DEFAULT_PROJECT_CONTEXT: Final[dict[str, object]] = {
    "project_type": "generic",
    "terminology": {
        # Minimal seed dictionary — callers extend per project.
        "倉庫": "warehouse",
        "荷主": "owner",
        "一覧": "list",
        "画面": "screen",
        "登録": "register",
        "更新": "update",
        "削除": "delete",
        "エラー": "error",
    },
    "sheet_hints": {},
}
