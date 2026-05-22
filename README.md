# Excel Spec Parser (Phase 1 + Phase 2)

Excel Specification Parsing System for Japanese enterprise projects.

- **Phase 1** — accepts `.xlsx` uploads, extracts workbook structure
  deterministically (sheets, cells, merged ranges, dimensions), normalizes
  the output, and writes a stable JSON document suitable for downstream
  layers.
- **Phase 2** — reads the Phase 1 JSON and classifies each worksheet into a
  standardized type (`form_design`, `list_definition`, `field_mapping`,
  `error_definition`, `register_logic`, `business_flow`, `api_definition`,
  `sql_definition`, `unknown`) using a deterministic rule-based engine
  (sheet-name patterns + keyword matching + structural analysis + optional
  developer-supplied project context).

Both phases are intentionally simple — no AI, no embeddings, no agents.

## Tech Stack

- Python 3.12+
- FastAPI + Uvicorn
- openpyxl
- pandas (declared per SDD; not required at runtime in Phase 1)
- Pydantic v2
- python-dotenv

## Project Structure

```
spec_parser/
├── app/
│   ├── main.py                          # FastAPI entry point
│   ├── api/
│   │   ├── upload.py                    # POST /upload
│   │   └── classify.py                  # POST /classify, GET /sheet-types
│   ├── config/settings.py               # env-driven settings + logging
│   ├── parsers/
│   │   ├── workbook_parser.py           # load workbook + metadata
│   │   └── sheet_parser.py              # cells / merged ranges / dimensions
│   ├── classifiers/                     # Phase 2: rule-based classifier
│   │   ├── sheet_classifier.py          # picks winning type + confidence
│   │   ├── rules_engine.py              # aggregates rule hits
│   │   ├── keyword_matcher.py           # cell-text keyword scans
│   │   └── structure_analyzer.py        # layout/pattern detection
│   ├── definitions/                     # Phase 2: declarative rule sets
│   │   ├── sheet_types.py
│   │   └── classification_rules.py
│   ├── services/
│   │   ├── workbook_service.py          # Phase 1 orchestration
│   │   ├── normalize_service.py
│   │   ├── storage_service.py
│   │   ├── classification_service.py    # Phase 2 orchestration
│   │   └── context_service.py           # project-context loader/merger
│   ├── schemas/                         # Pydantic schemas (workbook + classification)
│   ├── utils/                           # file_helper, excel_helper
│   ├── storage/json_storage.py          # atomic UTF-8 JSON writer
│   └── static/                          # vanilla HTML/CSS/JS frontend
├── uploads/                             # uploaded .xlsx files (runtime)
├── output/                              # normalized workbook .json (runtime)
│   └── classified/                      # Phase 2 classification .json (runtime)
├── tests/                               # pytest suite
├── requirements.txt
└── README.md
```

## Setup

```powershell
cd codes\apps\spec_parser
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run

```powershell
uvicorn app.main:app --reload
```

The server starts on `http://127.0.0.1:8000`. Interactive docs at `/docs`.

## Endpoints

### `GET /health`

```json
{ "status": "ok" }
```

### `POST /upload`

Multipart upload. Field name: `file`. Only `.xlsx` is accepted.

```powershell
curl.exe -X POST "http://127.0.0.1:8000/upload" -F "file=@.\sample.xlsx"
```

Response:

```json
{
  "workbook_name": "sample.xlsx",
  "sheet_count": 2,
  "output_file": "output/sample.json"
}
```

### `POST /classify` (Phase 2)

Classify the sheets of a parsed workbook. Accepts either a `filename` (a
JSON file previously produced by `POST /upload` and stored under the
`output/` directory) or an inline `workbook` object matching the Phase 1
schema. An optional `context` biases classification with project-specific
hints.

```powershell
curl.exe -X POST "http://127.0.0.1:8000/classify" `
  -H "Content-Type: application/json" `
  -d '{
        "filename": "sample.json",
        "context": {
          "project_type": "WMS",
          "sheet_hints": { "一覧項目": "list_definition" }
        }
      }'
```

Response (truncated):

```json
{
  "workbook_name": "sample.xlsx",
  "sheet_count": 2,
  "output_file": "output/classified/sample.json",
  "result": {
    "workbook_name": "sample.xlsx",
    "sheet_count": 2,
    "classified_sheets": [
      {
        "sheet_name": "画面設計",
        "sheet_type": "form_design",
        "confidence": 0.91,
        "score": 100,
        "matched_rules": [
          { "name": "sheet_name_contains_screen", "sheet_type": "form_design", "score": 50, "matched_keywords": ["画面"] }
        ],
        "scores_by_type": [
          { "sheet_type": "form_design", "score": 100 }
        ]
      }
    ]
  }
}
```

### `GET /sheet-types`

Returns the list of standardized sheet types and their human-readable
descriptions.

### `GET /classified/{filename}.json`

Fetches a saved classification JSON file from `output/classified/`.

## Output JSON Shape

```json
{
  "workbook_name": "warehouse.xlsx",
  "sheet_count": 1,
  "sheets": [
    {
      "sheet_name": "画面設計",
      "max_rows": 20,
      "max_columns": 10,
      "merged_ranges": [{ "start": "A1", "end": "D1" }],
      "cells": [
        {
          "row": 1,
          "column": 1,
          "coordinate": "A1",
          "value": "Warehouse Master",
          "is_merged": true
        }
      ]
    }
  ]
}
```

## Configuration

Copy `.env.example` to `.env` to override defaults:

| Variable           | Default            | Purpose                                |
| ------------------ | ------------------ | -------------------------------------- |
| `APP_NAME`         | `Excel Spec Parser`| FastAPI title                          |
| `LOG_LEVEL`        | `INFO`             | Python logging level                   |
| `UPLOAD_DIR`       | `uploads`          | Where uploads are written              |
| `OUTPUT_DIR`       | `output`           | Where parsed JSON is written           |
| `MAX_UPLOAD_BYTES` | `52428800` (50 MB) | Hard cap on incoming upload size       |

Relative paths resolve under the project root.

## Tests

```powershell
pytest -v
```

The suite covers parser correctness (including Japanese text, merged cells,
hidden rows, empty rows), service normalization rules, end-to-end pipeline,
and API contracts (valid upload, wrong extension, empty file, corrupted
xlsx, missing field).

## Design Notes

### Phase 1

- Empty, non-merged cells are dropped from output to keep payloads small;
  merged cells are always preserved (coordinates are load-bearing for
  downstream relationship mapping).
- JSON is written atomically (`.tmp` + rename) with `ensure_ascii=False` so
  Japanese characters round-trip cleanly.
- `WorkbookSchema` validates output before persistence — Phase 1 JSON is
  the contract for Phase 2+ AI layers.

### Phase 2

- Classification is **rule-based and deterministic** — no LLMs, no
  embeddings. The engine combines three rule families (sheet-name, cell
  keywords, structural patterns) plus optional developer context
  (`sheet_hints`), aggregates scores per type, and picks the winner.
- All rule sets live as plain data in
  `app/definitions/classification_rules.py` — tweak the lists, no code
  changes needed.
- Scores below the `MIN_CONFIDENT_SCORE` threshold (default 50) map to
  `unknown` rather than forcing a confident-looking but weak guess.
- `ProjectContext.sheet_hints` is the highest-signal input: a substring →
  sheet_type override that bypasses weak heuristics.
- Classification outputs are saved to `output/classified/<workbook>.json`
  and can be fetched via `GET /classified/{filename}` or rendered in the
  built-in UI.

### Project context file (optional)

Place a `project_context.json` next to this README to define defaults that
apply to every `/classify` call:

```json
{
  "project_type": "WMS",
  "terminology": { "倉庫": "warehouse", "荷主": "owner" },
  "sheet_hints": {
    "一覧項目": "list_definition",
    "登録":    "register_logic"
  }
}
```

In-request `context` payloads merge on top of this file.
