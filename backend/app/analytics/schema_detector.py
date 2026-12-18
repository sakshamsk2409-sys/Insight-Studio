import math
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from app.schemas.dataset import ColumnSchema, ColumnType


def _safe_float(val: Any) -> Optional[float]:
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 4)
    except (TypeError, ValueError):
        return None


def _safe_scalar(val: Any) -> Any:
    if val is None or pd.isna(val):
        return None
    if isinstance(val, (pd.Timestamp,)):
        return val.isoformat()
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        return _safe_float(val)
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    return str(val)


def infer_column_type(series: pd.Series) -> ColumnType:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    if pd.api.types.is_numeric_dtype(series):
        non_null = series.dropna()
        if len(non_null) > 0 and set(non_null.unique()).issubset({0, 1}) and len(non_null.unique()) <= 2:
            return "boolean"
        return "numeric"

    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if len(non_null) == 0:
        return "text"

    lower = non_null.str.lower()
    if lower.isin({"true", "false", "yes", "no", "t", "f", "y", "n", "0", "1"}).all() and lower.nunique() <= 2:
        return "boolean"

    # Try strict numeric (handles working.csv reload)
    num = pd.to_numeric(non_null, errors="coerce")
    if num.notna().all():
        return "numeric"

    # Try clean ISO datetime
    if non_null.str.contains(r"[-/:]", regex=True).mean() > 0.7:
        dt = pd.to_datetime(non_null, errors="coerce", format="mixed")
        if dt.notna().all():
            return "datetime"

    nunique = int(non_null.nunique())
    n = len(non_null)
    avg_len = float(non_null.str.len().mean())

    # High-cardinality long strings -> text; bounded/repeated strings -> categorical
    if avg_len > 40 or (n > 20 and nunique / n > 0.85 and avg_len > 15):
        return "text"
    if nunique <= max(30, int(n * 0.5)):
        return "categorical"
    if avg_len <= 24:
        return "categorical"
    return "text"


def detect_mixed_warning(series: pd.Series, eff_type: ColumnType) -> Optional[str]:
    if eff_type not in ("categorical", "text"):
        return None
    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if len(non_null) < 3:
        return None
    cleaned_num = non_null.str.replace(r"^[$€£¥]\s*", "", regex=True).str.replace(",", "", regex=False)
    num_ratio = float(pd.to_numeric(cleaned_num, errors="coerce").notna().mean())
    if 0.25 <= num_ratio < 1.0:
        return f"Mixed values: {round(num_ratio * 100)}% look numeric while others are text."
    return None


def build_column_schemas(
    df: pd.DataFrame,
    original_names: Dict[str, str],
    type_overrides: Optional[Dict[str, ColumnType]] = None,
) -> List[ColumnSchema]:
    overrides = type_overrides or {}
    total_rows = max(len(df), 1)
    schemas: List[ColumnSchema] = []

    for col_id in df.columns:
        orig = original_names.get(col_id, col_id)
        series = df[col_id]
        inferred = infer_column_type(series)
        effective = overrides.get(col_id, inferred)

        missing_count = int(series.isna().sum())
        missing_pct = round((missing_count / total_rows) * 100.0, 2)
        non_null = series.dropna()
        unique_count = int(non_null.nunique())

        # Possible identifier heuristic
        lower_name = orig.lower()
        name_hints_id = any(tok in lower_name for tok in ("id", "uuid", "code", "ref", "key", "number"))
        uniqueness_ratio = unique_count / max(len(non_null), 1)
        possible_id = bool(
            len(non_null) >= 3
            and uniqueness_ratio >= 0.95
            and (name_hints_id or effective in ("text", "categorical") or unique_count == len(non_null))
            and effective != "boolean"
        )

        examples = [_safe_scalar(v) for v in non_null.drop_duplicates().head(5).tolist()]

        min_val = max_val = mean_val = median_val = std_val = None
        if effective == "numeric":
            num_s = pd.to_numeric(series, errors="coerce").dropna()
            if len(num_s) > 0:
                min_val = _safe_float(num_s.min())
                max_val = _safe_float(num_s.max())
                mean_val = _safe_float(num_s.mean())
                median_val = _safe_float(num_s.median())
                std_val = _safe_float(num_s.std(ddof=1)) if len(num_s) > 1 else 0.0
        elif effective == "datetime":
            dt_s = pd.to_datetime(series, errors="coerce", format="mixed").dropna()
            if len(dt_s) > 0:
                min_val = dt_s.min().isoformat()
                max_val = dt_s.max().isoformat()

        mixed_warn = detect_mixed_warning(series, effective)

        schemas.append(
            ColumnSchema(
                original_name=orig,
                internal_id=col_id,
                inferred_type=inferred,
                effective_type=effective,
                pandas_dtype=str(series.dtype),
                possible_identifier=possible_id,
                missing_count=missing_count,
                missing_pct=missing_pct,
                unique_count=unique_count,
                example_values=examples,
                min_value=min_val,
                max_value=max_val,
                mean_value=mean_val,
                median_value=median_val,
                std_value=std_val,
                mixed_type_warning=mixed_warn,
            )
        )
    return schemas
