import time
from typing import Any, Dict, List, Tuple
import pandas as pd
from app.analytics.schema_detector import _safe_scalar
from app.schemas.dataset import ColumnSchema
from app.schemas.query import (
    FilterCondition,
    StructuredQueryRequest,
    StructuredQueryResponse,
)

OP_LABELS = {
    "eq": "equals",
    "neq": "does not equal",
    "gt": "is greater than",
    "gte": "is at least",
    "lt": "is less than",
    "lte": "is at most",
    "contains": "contains",
    "starts_with": "starts with",
    "ends_with": "ends with",
    "in_list": "is in",
    "between": "is between",
    "is_missing": "is missing",
    "is_not_missing": "is not missing",
}

AGG_LABELS = {
    "count": "Count",
    "sum": "Total",
    "avg": "Average",
    "median": "Median",
    "min": "Minimum",
    "max": "Maximum",
    "std": "Std Dev",
    "nunique": "Unique",
}


def apply_filters(
    df: pd.DataFrame,
    schema_map: Dict[str, ColumnSchema],
    filters: List[FilterCondition],
    logic: str = "AND",
) -> Tuple[pd.DataFrame, List[str]]:
    if not filters:
        return df, []

    masks: List[pd.Series] = []
    descriptions: List[str] = []

    for f in filters:
        if f.column_id not in schema_map:
            raise ValueError(f"Unknown filter column '{f.column_id}'.")
        col_schema = schema_map[f.column_id]
        s = df[f.column_id]
        op = f.operator

        if op == "is_missing":
            mask = s.isna()
            descriptions.append(f'"{col_schema.original_name}" is missing')
        elif op == "is_not_missing":
            mask = s.notna()
            descriptions.append(f'"{col_schema.original_name}" is not missing')
        elif op in ("gt", "gte", "lt", "lte", "between"):
            if col_schema.effective_type == "datetime":
                s_cmp = pd.to_datetime(s, errors="coerce", format="mixed")
                v1 = pd.to_datetime(f.value, errors="coerce")
                if pd.isna(v1):
                    raise ValueError(f'Filter value "{f.value}" is not a valid date for "{col_schema.original_name}".')
                if op == "between":
                    v2 = pd.to_datetime(f.value_to, errors="coerce")
                    if pd.isna(v2):
                        raise ValueError("Second date value is required for 'Between' filter.")
                    mask = (s_cmp >= v1) & (s_cmp <= v2)
                    descriptions.append(f'"{col_schema.original_name}" between {f.value} and {f.value_to}')
                elif op == "gt":
                    mask = s_cmp > v1
                    descriptions.append(f'"{col_schema.original_name}" > {f.value}')
                elif op == "gte":
                    mask = s_cmp >= v1
                    descriptions.append(f'"{col_schema.original_name}" >= {f.value}')
                elif op == "lt":
                    mask = s_cmp < v1
                    descriptions.append(f'"{col_schema.original_name}" < {f.value}')
                else:
                    mask = s_cmp <= v1
                    descriptions.append(f'"{col_schema.original_name}" <= {f.value}')
            else:
                s_num = pd.to_numeric(s, errors="coerce")
                try:
                    v1 = float(f.value)
                except (TypeError, ValueError) as exc:
                    raise ValueError(f'Numeric value required for "{col_schema.original_name}" filter.') from exc
                if op == "between":
                    try:
                        v2 = float(f.value_to)
                    except (TypeError, ValueError) as exc:
                        raise ValueError("Upper numeric bound is required for 'Between' filter.") from exc
                    mask = (s_num >= v1) & (s_num <= v2)
                    descriptions.append(f'"{col_schema.original_name}" between {v1} and {v2}')
                elif op == "gt":
                    mask = s_num > v1
                    descriptions.append(f'"{col_schema.original_name}" > {v1}')
                elif op == "gte":
                    mask = s_num >= v1
                    descriptions.append(f'"{col_schema.original_name}" >= {v1}')
                elif op == "lt":
                    mask = s_num < v1
                    descriptions.append(f'"{col_schema.original_name}" < {v1}')
                else:
                    mask = s_num <= v1
                    descriptions.append(f'"{col_schema.original_name}" <= {v1}')
        elif op in ("eq", "neq"):
            if col_schema.effective_type == "numeric":
                try:
                    v1 = float(f.value)
                    s_num = pd.to_numeric(s, errors="coerce")
                    mask = (s_num == v1) if op == "eq" else (s_num != v1)
                except (TypeError, ValueError):
                    mask = (s.astype(str) == str(f.value)) if op == "eq" else (s.astype(str) != str(f.value))
            elif col_schema.effective_type == "boolean":
                target_b = str(f.value).strip().lower() in ("true", "1", "yes", "t", "y")
                s_b = s.astype(str).str.strip().str.lower().isin(["true", "1", "yes", "t", "y"])
                mask = (s_b == target_b) if op == "eq" else (s_b != target_b)
            else:
                s_str = s.fillna("").astype(str).str.strip()
                target = str(f.value or "").strip()
                mask = (s_str.str.lower() == target.lower()) if op == "eq" else (s_str.str.lower() != target.lower())
            descriptions.append(f'"{col_schema.original_name}" {OP_LABELS[op]} "{f.value}"')
        elif op in ("contains", "starts_with", "ends_with"):
            target = str(f.value or "").strip().lower()
            s_str = s.fillna("").astype(str).str.lower()
            if op == "contains":
                mask = s_str.str.contains(target, regex=False, na=False)
            elif op == "starts_with":
                mask = s_str.str.startswith(target, na=False)
            else:
                mask = s_str.str.endswith(target, na=False)
            descriptions.append(f'"{col_schema.original_name}" {OP_LABELS[op]} "{f.value}"')
        elif op == "in_list":
            raw_list = f.value if isinstance(f.value, list) else str(f.value or "").split(",")
            items = {str(x).strip().lower() for x in raw_list if str(x).strip()}
            mask = s.fillna("").astype(str).str.strip().str.lower().isin(items)
            descriptions.append(f'"{col_schema.original_name}" in [{", ".join(sorted(items)[:5])}]')
        else:
            raise ValueError(f"Unsupported filter operator: {op}")

        masks.append(mask.fillna(False))

    combined = masks[0]
    for m in masks[1:]:
        combined = (combined & m) if logic == "AND" else (combined | m)

    return df[combined], descriptions


def execute_structured_query(
    df: pd.DataFrame,
    schemas: List[ColumnSchema],
    req: StructuredQueryRequest,
) -> StructuredQueryResponse:
    t0 = time.perf_counter()
    schema_map = {s.internal_id: s for s in schemas}

    filtered_df, filter_descs = apply_filters(df, schema_map, req.filters, req.filter_logic)
    matching_rows = int(len(filtered_df))

    for col in req.columns + req.group_by:
        if col not in schema_map:
            raise ValueError(f"Unknown column '{col}'.")

    for agg in req.aggregations:
        if agg.column_id not in schema_map:
            raise ValueError(f"Unknown aggregation column '{agg.column_id}'.")
        if agg.func in ("sum", "avg", "median", "std") and schema_map[agg.column_id].effective_type != "numeric":
            raise ValueError(
                f'Aggregation "{agg.func}" requires a numeric column, but "{schema_map[agg.column_id].original_name}" is {schema_map[agg.column_id].effective_type}.'
            )

    column_labels: Dict[str, str] = {}

    if req.group_by or req.aggregations:
        work = filtered_df.copy()
        agg_cols: List[str] = []
        agg_spec: Dict[str, Tuple[str, Any]] = {}

        for idx, agg in enumerate(req.aggregations):
            out_key = agg.alias or f"{agg.func}_{agg.column_id}_{idx}"
            col_name = schema_map[agg.column_id].original_name
            column_labels[out_key] = f"{AGG_LABELS[agg.func]} of {col_name}"
            agg_cols.append(out_key)

            if agg.func in ("sum", "avg", "median", "std", "min", "max") and schema_map[agg.column_id].effective_type == "numeric":
                work[agg.column_id] = pd.to_numeric(work[agg.column_id], errors="coerce")

            pd_func = {
                "count": "count",
                "sum": "sum",
                "avg": "mean",
                "median": "median",
                "min": "min",
                "max": "max",
                "std": "std",
                "nunique": "nunique",
            }[agg.func]
            agg_spec[out_key] = (agg.column_id, pd_func)

        if req.group_by:
            for g in req.group_by:
                column_labels[g] = schema_map[g].original_name
                if schema_map[g].effective_type == "datetime":
                    work[g] = pd.to_datetime(work[g], errors="coerce").dt.strftime("%Y-%m-%d").fillna("(Missing)")
                else:
                    work[g] = work[g].fillna("(Missing)")
            if agg_spec:
                result_df = work.groupby(req.group_by, as_index=False, dropna=False).agg(**agg_spec)
            else:
                result_df = work.groupby(req.group_by, as_index=False, dropna=False).size().rename(columns={"size": "row_count"})
                column_labels["row_count"] = "Row Count"
        else:
            # Whole-table summary aggregations without group_by
            row_dict: Dict[str, Any] = {}
            for out_key, (col_id, pd_func) in agg_spec.items():
                ser = work[col_id]
                if pd_func == "count":
                    row_dict[out_key] = int(ser.notna().sum())
                elif pd_func == "nunique":
                    row_dict[out_key] = int(ser.dropna().nunique())
                else:
                    val = getattr(ser.dropna(), pd_func)() if len(ser.dropna()) > 0 else None
                    row_dict[out_key] = _safe_scalar(val)
            result_df = pd.DataFrame([row_dict])
    else:
        selected = req.columns if req.columns else [s.internal_id for s in schemas]
        result_df = filtered_df[selected].copy()
        for c in selected:
            column_labels[c] = schema_map[c].original_name

    # Sorting
    if req.sort_by:
        sort_cols = [s.column_id for s in req.sort_by if s.column_id in result_df.columns]
        sort_dirs = [s.direction == "asc" for s in req.sort_by if s.column_id in result_df.columns]
        if sort_cols:
            result_df = result_df.sort_values(by=sort_cols, ascending=sort_dirs, kind="mergesort", na_position="last")

    matching_after_agg = int(len(result_df))
    limited_df = result_df.head(req.limit)

    out_cols = list(limited_df.columns)
    rows: List[Dict[str, Any]] = []
    for _, r in limited_df.iterrows():
        rows.append({c: _safe_scalar(r[c]) for c in out_cols})

    # Plain-English summary
    parts: List[str] = []
    if req.aggregations:
        agg_str = ", ".join(column_labels[k] for k in column_labels if k not in req.group_by)
        parts.append(f"Calculate {agg_str}")
    elif req.columns:
        parts.append("Select " + ", ".join(schema_map[c].original_name for c in req.columns))
    else:
        parts.append("Show all columns")

    if req.group_by:
        parts.append("grouped by " + ", ".join(schema_map[g].original_name for g in req.group_by))
    if filter_descs:
        joiner = f" {req.filter_logic} "
        parts.append("where " + joiner.join(filter_descs))
    if req.sort_by:
        sort_str = ", ".join(
            f"{column_labels.get(s.column_id, s.column_id)} ({s.direction})" for s in req.sort_by
        )
        parts.append(f"sorted by {sort_str}")
    parts.append(f"limited to {req.limit} rows")
    summary_english = " ".join(parts) + "."

    # Suggest a chart if result is aggregated and small enough
    suggested_chart = None
    if req.group_by and len(rows) > 0 and len(rows) <= 50:
        x_col = req.group_by[0]
        metric_cols = [c for c in out_cols if c not in req.group_by]
        if metric_cols:
            y_col = metric_cols[0]
            x_type = schema_map[x_col].effective_type if x_col in schema_map else "categorical"
            suggested_chart = {
                "chart_type": "line" if x_type == "datetime" else "bar",
                "x_key": x_col,
                "y_key": y_col,
                "x_label": column_labels.get(x_col, x_col),
                "y_label": column_labels.get(y_col, y_col),
            }

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return StructuredQueryResponse(
        summary_english=summary_english,
        columns=out_cols,
        column_labels=column_labels,
        rows=rows,
        matching_rows=matching_after_agg if (req.group_by or req.aggregations) else matching_rows,
        returned_rows=len(rows),
        execution_ms=elapsed_ms,
        suggested_chart=suggested_chart,
    )
