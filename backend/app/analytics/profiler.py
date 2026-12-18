import math
from typing import Any, Dict, List, Literal, Optional
import pandas as pd
from app.analytics.schema_detector import _safe_float, _safe_scalar
from app.schemas.dataset import ColumnSchema, DatasetOverview, DatasetPreviewResponse


def format_bytes(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def build_dataset_overview(
    dataset_id: str,
    name: str,
    df: pd.DataFrame,
    schemas: List[ColumnSchema],
) -> DatasetOverview:
    row_count = int(len(df))
    column_count = int(len(df.columns))
    total_cells = max(row_count * max(column_count, 1), 1)
    total_missing = int(df.isna().sum().sum())
    missing_pct = round((total_missing / total_cells) * 100.0, 2)
    duplicate_rows = int(df.duplicated().sum())
    memory_bytes = int(df.memory_usage(deep=True).sum())

    type_counts = {"numeric": 0, "categorical": 0, "datetime": 0, "boolean": 0, "text": 0}
    for s in schemas:
        type_counts[s.effective_type] = type_counts.get(s.effective_type, 0) + 1

    numeric_summary: List[Dict[str, Any]] = []
    categorical_summary: List[Dict[str, Any]] = []

    for s in schemas:
        series = df[s.internal_id]
        if s.effective_type == "numeric":
            num = pd.to_numeric(series, errors="coerce").dropna()
            if len(num) > 0:
                numeric_summary.append(
                    {
                        "column_id": s.internal_id,
                        "column": s.original_name,
                        "count": int(len(num)),
                        "mean": _safe_float(num.mean()),
                        "std": _safe_float(num.std(ddof=1)) if len(num) > 1 else 0.0,
                        "min": _safe_float(num.min()),
                        "p25": _safe_float(num.quantile(0.25)),
                        "median": _safe_float(num.median()),
                        "p75": _safe_float(num.quantile(0.75)),
                        "max": _safe_float(num.max()),
                    }
                )
        elif s.effective_type in ("categorical", "boolean"):
            vc = series.dropna().astype(str).value_counts()
            top_val = str(vc.index[0]) if len(vc) > 0 else None
            top_freq = int(vc.iloc[0]) if len(vc) > 0 else 0
            categorical_summary.append(
                {
                    "column_id": s.internal_id,
                    "column": s.original_name,
                    "count": int(series.notna().sum()),
                    "unique": int(series.dropna().nunique()),
                    "top_value": top_val,
                    "top_frequency": top_freq,
                }
            )

    return DatasetOverview(
        dataset_id=dataset_id,
        name=name,
        row_count=row_count,
        column_count=column_count,
        total_missing_cells=total_missing,
        missing_cells_pct=missing_pct,
        duplicate_rows=duplicate_rows,
        numeric_columns=type_counts["numeric"],
        categorical_columns=type_counts["categorical"],
        date_columns=type_counts["datetime"],
        boolean_columns=type_counts["boolean"],
        text_columns=type_counts["text"],
        memory_usage_bytes=memory_bytes,
        memory_usage_human=format_bytes(memory_bytes),
        numeric_summary=numeric_summary,
        categorical_summary=categorical_summary,
    )


def build_dataset_preview(
    df: pd.DataFrame,
    schemas: List[ColumnSchema],
    page: int = 1,
    page_size: int = 25,
    mode: Literal["page", "head", "tail"] = "page",
    search: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_dir: Literal["asc", "desc"] = "asc",
) -> DatasetPreviewResponse:
    work = df
    if search and search.strip():
        q = search.strip().lower()
        mask = pd.Series(False, index=work.index)
        for col in work.columns:
            mask = mask | work[col].astype(str).str.lower().str.contains(q, regex=False, na=False)
        work = work[mask]

    if sort_by and sort_by in work.columns:
        work = work.sort_values(by=sort_by, ascending=(sort_dir == "asc"), kind="mergesort", na_position="last")

    total_rows = int(len(work))
    if mode == "head":
        sliced = work.head(page_size)
        total_pages = 1
        page = 1
    elif mode == "tail":
        sliced = work.tail(page_size)
        total_pages = 1
        page = 1
    else:
        total_pages = max(1, math.ceil(total_rows / page_size))
        page = max(1, min(page, total_pages))
        start = (page - 1) * page_size
        sliced = work.iloc[start : start + page_size]

    rows: List[Dict[str, Any]] = []
    for _, row in sliced.iterrows():
        rows.append({col: _safe_scalar(row[col]) for col in work.columns})

    return DatasetPreviewResponse(
        columns=schemas,
        rows=rows,
        total_rows=total_rows,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        mode=mode,
    )
