# Insight Studio

**Insight Studio** is a local-first, full-stack business analytics web application designed for non-technical users to upload CSV files, automatically understand dataset schemas, inspect and clean data quality issues, run visual and natural-language queries, perform statistical analysis, generate interactive Plotly dashboards, and export reports.

---

## Architecture Overview

```
Data analytics/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, explicit CORS, router wiring
│   │   ├── config.py            # Environment settings (upload limit, paths, CORS, optional LLM hook)
│   │   ├── schemas/             # Pydantic v2 validation models
│   │   ├── storage/             # Modular storage interfaces (SQLiteMetadataStore + LocalFileStore)
│   │   ├── services/            # DatasetService + DatasetCache (invalidated on transforms)
│   │   ├── analytics/           # csv_ingestion, schema_detector, profiler, data_quality, statistics
│   │   ├── query/               # Allowlisted structured query engine + local rule-based NL parser
│   │   ├── charts/              # Smart chart recommender + Plotly figure builder & sampler
│   │   ├── exports/             # Filtered/Cleaned CSV, JSON summary, printable HTML & PDF reports
│   │   └── api/                 # Modular REST API endpoints
│   └── tests/                   # Pytest integration & unit suite
├── frontend/
│   ├── src/
│   │   ├── api/client.ts        # Typed HTTP & upload-progress client
│   │   ├── types/index.ts       # Shared TypeScript interfaces
│   │   └── components/          # Shell, Upload, Overview, Explorer, Quality, Statistics, Charts, Query, Dashboards, Reports
│   └── src/__tests__/           # Vitest + React Testing Library UI tests
├── sample_data/                 # 8 realistic & edge-case CSV files
├── .env.example
└── .gitignore
```

### Design & Security Principles
- **No hardcoded columns**: Every dropdown, filter, chart, statistic, and query reads the uploaded dataset's actual inferred schema and internal column IDs.
- **Working-copy isolation**: Uploaded `original.csv` files are never mutated. Cleaning actions operate on `working.csv` with per-step snapshots for lossless **Undo** and **Reset to Original**.
- **Safe execution**: No `eval`, `exec`, dynamic Python, or raw SQL execution on dataset contents. Queries use a strictly allowlisted Pydantic structure.
- **Modular storage**: `DatasetBlobStore` and `MetadataStore` abstract interfaces separate storage from business logic for future cloud storage support.

---

## API Documentation

Interactive OpenAPI/Swagger docs are served automatically at `http://127.0.0.1:8000/docs` when the backend runs.

### Datasets & Profiling
- `GET /api/health` — Backend health check
- `GET /api/datasets/samples` — List built-in sample CSV filenames
- `POST /api/datasets/load-sample/{sample_name}` — Load a sample CSV into the workspace
- `POST /api/datasets/upload` — Upload CSV (UTF-8 validation, delimiter detection, duplicate header preservation, ambiguous conversion detection)
- `GET /api/datasets` — List uploaded datasets
- `GET /api/datasets/{dataset_id}` — Dataset metadata, schema, and pending ambiguous conversions
- `POST /api/datasets/{dataset_id}/confirm-conversions` — Confirm/reject ambiguous numeric/date conversions
- `POST /api/datasets/{dataset_id}/override-type` — Manually override a column's data type
- `GET /api/datasets/{dataset_id}/overview` — Row/column KPIs, memory estimate, numeric & categorical summaries
- `GET /api/datasets/{dataset_id}/preview` — Server-side paginated preview (`page`, `page_size`, `mode=page|head|tail`, `search`, `sort_by`, `sort_dir`)
- `DELETE /api/datasets/{dataset_id}` — Delete dataset metadata and files

### Data Quality & Cleaning
- `GET /api/datasets/{dataset_id}/quality` — Missingness, duplicates, constant columns, high cardinality, IQR outliers, mixed types, suspicious dates
- `GET /api/datasets/{dataset_id}/history` — Operation history on the working copy
- `POST /api/datasets/{dataset_id}/transform` — Preview (`preview_only: true`) or apply cleaning operations (`remove_duplicates`, `drop_missing_rows`, `fill_numeric_mean`, `fill_numeric_median`, `fill_categorical_mode`, `rename_column`, `change_type`, `remove_columns`, `trim_whitespace`)
- `POST /api/datasets/{dataset_id}/undo` — Undo last transformation
- `POST /api/datasets/{dataset_id}/reset` — Reset working copy to the original CSV

### Statistics, Queries, Charts, Dashboards & Exports
- `GET /api/datasets/{dataset_id}/statistics` — Descriptive stats, Pearson/Spearman correlations, covariance, IQR & Z-score outliers, 95% confidence intervals
- `POST /api/datasets/{dataset_id}/statistics/crosstab` — Two-way categorical crosstab
- `POST /api/datasets/{dataset_id}/statistics/regression` — Simple linear regression with plain-English interpretation
- `POST /api/query/run` — Execute structured query (13 filter operators, `AND`/`OR`, `group_by`, 8 aggregations, sorting, limit)
- `POST /api/query/parse-nl` — Local rule-based natural-language query parser (no API key required)
- `GET /api/datasets/{dataset_id}/charts/recommendations` — Automatic chart recommendations with explanations
- `POST /api/charts/render` — Render Plotly figure JSON (14 chart types with automatic category bounding & point sampling)
- `GET / POST /api/dashboards` & `GET / PUT / DELETE /api/dashboards/{dashboard_id}` — Persist and reopen dashboards in SQLite
- `POST /api/datasets/{dataset_id}/export/{csv|json|html|pdf}` — Download cleaned/filtered CSV, summary JSON, printable HTML report, or PDF report

---

## Local Setup & Run Commands (Windows PowerShell)

### 1. Backend Setup
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r backend\requirements.txt
Copy-Item .env.example .env
```

### 2. Frontend Setup
```powershell
npm --prefix frontend install
```

### 3. Run Both Servers Locally
Terminal 1 (FastAPI backend on `http://127.0.0.1:8000`):
```powershell
Push-Location backend
..\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2 (Vite React frontend on `http://localhost:5173`):
```powershell
npm --prefix frontend run dev
```

### 4. Run Automated Tests
Backend (Pytest):
```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m pytest -v
Pop-Location
```

Frontend (Vitest + Production TypeScript Build):
```powershell
npm --prefix frontend test
npm --prefix frontend run build
```

---

## Performance, Tested Sizes & Known Limitations
- **Tested dataset sizes**: Verified interactively and via automated tests on CSVs up to ~120 rows × 11 columns across 8 sample datasets (`retail_sales.csv`, `students.csv`, `financial_transactions.csv`, `sensor_measurements.csv`, `customer_records.csv`, `missing_values_edge.csv`, `mixed_types.csv`, `duplicate_rows.csv`).
- **Large CSV safeguards**: Default upload limit is 50 MB (`INSIGHT_MAX_UPLOAD_MB`). Table explorer enforces server-side pagination (max 200 rows/page). Scatter/box/violin/line charts automatically sample beyond `max_points` (1500 default) and bar/donut charts collapse excess categories into `"Other"`. Overview, quality, and statistics responses are cached in memory and invalidated on any mutation.
- **Known limitations**:
  - Only UTF-8 / UTF-8-SIG CSV files are supported; non-UTF-8 encodings (e.g. Latin-1/UTF-16) return an error asking the user to re-export as UTF-8.
  - Optional external LLM NL parsing (`INSIGHT_LLM_PROVIDER`) is an interface hook defaulting to `"none"`; out-of-the-box NL queries use the deterministic local rule-based parser and reject unsupported predictive/causal questions.
  - PDF export (`fpdf2`) converts characters outside Latin-1 using safe replacement so reports never crash on Unicode symbols.
