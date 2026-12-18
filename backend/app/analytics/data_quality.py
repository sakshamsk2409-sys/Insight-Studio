from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple
import pandas as pd
from app.analytics.csv_ingestion import apply_column_conversion, parse_csv_bytes
from app.analytics.schema_detector import _safe_scalar, detect_mixed_warning
from app.config import settings
from app.schemas.dataset import ColumnSchema, ColumnType
from app.schemas.quality import (
    OperationHistoryEntry,
    QualityColumnIssue,
    QualityReport,
    TransformRequest,
    TransformResponse,
)
from app.services.dataset_service import DatasetService


def inspect_data_quality(dataset_id: str, df: pd.DataFrame, schemas: List[ColumnSchema]) -> QualityReport:
    total_rows = max(len(df), 1)
    duplicate_rows = int(df.duplicated().sum())
    total_missing = int(df.isna().sum().sum())

    constant_cols: List[str] = []
    high_card_cols: List[str] = []
    mixed_cols: List[str] = []
    suspicious_date_cols: List[str] = []
    col_issues: List[QualityColumnIssue] = []

    for s in schemas:
        series = df[s.internal_id]
        non_null = series.dropna()
        nunique = int(non_null.nunique())
        is_constant = len(non_null) > 0 and nunique <= 1
        is_high_card = (
            s.effective_type in ("categorical", "text")
            and len(non_null) >= 10
            and nunique > 25
            and (nunique / max(len(non_null), 1)) > 0.7
        )

        outlier_count = 0
        if s.effective_type == "numeric":
            num = pd.to_numeric(series, errors="coerce").dropna()
            if len(num) >= 4:
                q1 = float(num.quantile(0.25))
                q3 = float(num.quantile(0.75))
                iqr = q3 - q1
                if iqr > 0:
                    low = q1 - 1.5 * iqr
                    high = q3 + 1.5 * iqr
                    outlier_count = int(((num < low) | (num > high)).sum())

        mixed_issue = detect_mixed_warning(series, s.effective_type)
        suspicious_count = 0
        suspicious_examples: List[str] = []
        if s.effective_type == "datetime":
            dt = pd.to_datetime(series, errors="coerce", format="mixed")
            # Missing after coercion when original non-null wasn't NaT, or future/ancient dates
            raw_non_null = series.notna()
            bad_parse = raw_non_null & dt.isna()
            extreme = dt.notna() & ((dt.dt.year < 1900) | (dt.dt.year > 2100))
            susp_mask = bad_parse | extreme
            suspicious_count = int(susp_mask.sum())
            if suspicious_count > 0:
                suspicious_examples = [str(v) for v in series[susp_mask].head(4).tolist()]

        if is_constant:
            constant_cols.append(s.original_name)
        if is_high_card:
            high_card_cols.append(s.original_name)
        if mixed_issue:
            mixed_cols.append(s.original_name)
        if suspicious_count > 0:
            suspicious_date_cols.append(s.original_name)

        col_issues.append(
            QualityColumnIssue(
                column_id=s.internal_id,
                original_name=s.original_name,
                effective_type=s.effective_type,
                missing_count=s.missing_count,
                missing_pct=s.missing_pct,
                unique_count=nunique,
                is_constant=is_constant,
                is_high_cardinality=is_high_card,
                outlier_count=outlier_count,
                mixed_type_issue=mixed_issue,
                suspicious_date_count=suspicious_count,
                suspicious_date_examples=suspicious_examples,
            )
        )

    return QualityReport(
        dataset_id=dataset_id,
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        duplicate_rows=duplicate_rows,
        total_missing_cells=total_missing,
        constant_columns=constant_cols,
        high_cardinality_columns=high_card_cols,
        mixed_type_columns=mixed_cols,
        suspicious_date_columns=suspicious_date_cols,
        columns=col_issues,
    )


def _execute_transform_on_df(
    df: pd.DataFrame,
    schemas: List[ColumnSchema],
    orig_names: Dict[str, str],
    req: TransformRequest,
) -> Tuple[pd.DataFrame, Dict[str, str], Dict[str, ColumnType], str, int]:
    work = df.copy()
    names = dict(orig_names)
    overrides: Dict[str, ColumnType] = {
        s.internal_id: s.effective_type for s in schemas if s.effective_type != s.inferred_type
    }
    schema_map = {s.internal_id: s for s in schemas}
    target_cols = [c for c in req.columns if c in work.columns]

    op = req.operation
    affected_rows = 0
    summary = ""

    if op == "remove_duplicates":
        before = len(work)
        work = work.drop_duplicates(subset=target_cols if target_cols else None)
        affected_rows = before - len(work)
        summary = f"Removed {affected_rows} duplicate row(s)."

    elif op == "drop_missing_rows":
        before = len(work)
        work = work.dropna(subset=target_cols if target_cols else None)
        affected_rows = before - len(work)
        summary = f"Dropped {affected_rows} row(s) containing missing values."

    elif op in ("fill_numeric_mean", "fill_numeric_median"):
        cols = target_cols or [s.internal_id for s in schemas if s.effective_type == "numeric"]
        filled_cols = []
        for c in cols:
            num = pd.to_numeric(work[c], errors="coerce")
            na_count = int(num.isna().sum())
            if na_count > 0 and num.notna().any():
                fill_val = float(num.mean()) if op == "fill_numeric_mean" else float(num.median())
                work[c] = num.fillna(round(fill_val, 4))
                affected_rows += na_count
                filled_cols.append(names.get(c, c))
        strategy = "mean" if op == "fill_numeric_mean" else "median"
        summary = (
            f"Filled {affected_rows} missing cell(s) with column {strategy} across: {', '.join(filled_cols)}."
            if filled_cols
            else "No missing numeric cells needed filling."
        )

    elif op == "fill_categorical_mode":
        cols = target_cols or [s.internal_id for s in schemas if s.effective_type in ("categorical", "text", "boolean")]
        filled_cols = []
        for c in cols:
            na_count = int(work[c].isna().sum())
            mode_series = work[c].dropna().mode()
            if na_count > 0 and len(mode_series) > 0:
                work[c] = work[c].fillna(mode_series.iloc[0])
                affected_rows += na_count
                filled_cols.append(names.get(c, c))
        summary = (
            f"Filled {affected_rows} missing cell(s) with mode across: {', '.join(filled_cols)}."
            if filled_cols
            else "No missing categorical cells needed filling."
        )

    elif op == "rename_column":
        if not target_cols:
            raise ValueError("Select a column to rename.")
        col_id = target_cols[0]
        new_name = str(req.params.get("new_name", "")).strip()
        if not new_name:
            raise ValueError("New column name cannot be empty.")
        old_name = names.get(col_id, col_id)
        names[col_id] = new_name
        summary = f'Renamed column "{old_name}" to "{new_name}".'

    elif op == "change_type":
        if not target_cols:
            raise ValueError("Select a column to change type.")
        col_id = target_cols[0]
        new_type = req.params.get("new_type")
        if new_type not in ("numeric", "categorical", "boolean", "datetime", "text"):
            raise ValueError("Invalid target column type.")
        before_na = int(work[col_id].isna().sum())
        work = apply_column_conversion(work, col_id, new_type)
        after_na = int(work[col_id].isna().sum())
        affected_rows = max(0, after_na - before_na)
        overrides[col_id] = new_type
        summary = f'Changed "{names.get(col_id, col_id)}" to {new_type}.'

    elif op == "remove_columns":
        if not target_cols:
            raise ValueError("Select at least one column to remove.")
        if len(target_cols) >= len(work.columns):
            raise ValueError("Cannot remove every column from the dataset.")
        removed_names = [names.get(c, c) for c in target_cols]
        work = work.drop(columns=target_cols)
        for c in target_cols:
            names.pop(c, None)
            overrides.pop(c, None)
        summary = f"Removed column(s): {', '.join(removed_names)}."

    elif op == "trim_whitespace":
        cols = target_cols or [
            s.internal_id for s in schemas if s.effective_type in ("categorical", "text")
        ]
        changed = 0
        for c in cols:
            if c in work.columns and not pd.api.types.is_numeric_dtype(work[c]):
                before_s = work[c].astype(str)
                mask_non_null = work[c].notna()
                trimmed = work[c].where(~mask_non_null, work[c].astype(str).str.strip())
                diff = int((before_s != trimmed.astype(str)).sum())
                changed += diff
                work[c] = trimmed
        affected_rows = changed
        summary = f"Trimmed leading/trailing whitespace in {affected_rows} cell(s)."

    return work, names, overrides, summary, affected_rows


def preview_or_apply_transform(
    service: DatasetService,
    dataset_id: str,
    req: TransformRequest,
) -> TransformResponse:
    df, schemas, orig_names = service.load_working_df(dataset_id)
    rows_before, cols_before = int(len(df)), int(len(df.columns))

    new_df, new_names, overrides, summary, affected_rows = _execute_transform_on_df(
        df, schemas, orig_names, req
    )
    rows_after, cols_after = int(len(new_df)), int(len(new_df.columns))

    sample_rows: List[Dict[str, Any]] = []
    for _, row in new_df.head(8).iterrows():
        sample_rows.append({new_names.get(col, col): _safe_scalar(row[col]) for col in new_df.columns})

    if req.preview_only:
        history = [OperationHistoryEntry(**h) for h in service.metadata.get_operations(dataset_id)]
        return TransformResponse(
            preview_only=True,
            summary=summary,
            rows_before=rows_before,
            rows_after=rows_after,
            cols_before=cols_before,
            cols_after=cols_after,
            affected_rows=affected_rows,
            sample_rows=sample_rows,
            history=history,
        )

    existing_ops = service.metadata.get_operations(dataset_id)
    next_step = (existing_ops[-1]["step"] + 1) if existing_ops else 1
    # Save pre-operation snapshot + metadata for lossless undo
    import json
    prev_overrides = {
        s.internal_id: s.effective_type for s in schemas if s.effective_type != s.inferred_type
    }
    service.files.save_snapshot_csv(dataset_id, next_step, df.to_csv(index=False))
    service.files.save_snapshot_meta(
        dataset_id,
        next_step,
        json.dumps({"original_names": orig_names, "type_overrides": prev_overrides}),
    )

    service.save_working_df(dataset_id, new_df, new_names, type_overrides=overrides)
    now = datetime.now(timezone.utc).isoformat()
    service.metadata.add_operation(
        {
            "dataset_id": dataset_id,
            "step": next_step,
            "operation": req.operation,
            "description": summary,
            "columns": req.columns,
            "params": req.params,
            "rows_before": rows_before,
            "rows_after": rows_after,
            "cols_before": cols_before,
            "cols_after": cols_after,
            "applied_at": now,
        }
    )
    history = [OperationHistoryEntry(**h) for h in service.metadata.get_operations(dataset_id)]
    return TransformResponse(
        preview_only=False,
        summary=summary,
        rows_before=rows_before,
        rows_after=rows_after,
        cols_before=cols_before,
        cols_after=cols_after,
        affected_rows=affected_rows,
        sample_rows=sample_rows,
        history=history,
    )


def undo_last_transform(service: DatasetService, dataset_id: str) -> List[OperationHistoryEntry]:
    import io
    import json
    last = service.metadata.pop_last_operation(dataset_id)
    if not last:
        raise ValueError("No operations to undo.")
    step = last["step"]
    snap_csv = service.files.read_snapshot_csv(dataset_id, step)
    meta_raw = service.files.read_snapshot_meta(dataset_id, step)
    service.files.delete_snapshots_from(dataset_id, step)
    service.files.save_working_csv(dataset_id, snap_csv)

    restored_df = pd.read_csv(io.StringIO(snap_csv), dtype=str, keep_default_na=True)
    if meta_raw:
        meta = json.loads(meta_raw)
        orig_names = meta.get("original_names", {c: c for c in restored_df.columns})
        overrides = meta.get("type_overrides", {})
    else:
        record = service._require_record(dataset_id)
        existing_names = {c["internal_id"]: c["original_name"] for c in record["schema"]}
        orig_names = {col: existing_names.get(col, col) for col in restored_df.columns}
        overrides = {}
    service.save_working_df(dataset_id, restored_df, orig_names, type_overrides=overrides)
    return [OperationHistoryEntry(**h) for h in service.metadata.get_operations(dataset_id)]


def reset_to_original(service: DatasetService, dataset_id: str) -> List[OperationHistoryEntry]:
    service._require_record(dataset_id)
    raw_bytes = service.files.read_original_bytes(dataset_id)
    parsed = parse_csv_bytes(raw_bytes, max_bytes=settings.max_upload_bytes)
    service.files.reset_to_original_csv(dataset_id, parsed.df.to_csv(index=False))
    service.metadata.clear_operations(dataset_id)
    service.save_working_df(dataset_id, parsed.df, parsed.original_names, clear_ambiguous=False)
    return []
