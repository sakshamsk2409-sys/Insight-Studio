import math
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from scipy import stats
from app.analytics.schema_detector import _safe_float, _safe_scalar
from app.schemas.dataset import ColumnSchema
from app.schemas.stats import (
    ConfidenceIntervalColumn,
    CorrelationMatrix,
    CrosstabResponse,
    DescriptiveStatColumn,
    OutlierAnalysisColumn,
    RegressionResponse,
    StatisticsSummaryResponse,
)

CAUSATION_NOTE = (
    "Correlation shows how strongly two numeric columns move together, "
    "but correlation alone does not prove causation — hidden factors or coincidence may explain the relationship."
)


def _matrix_from_df(
    corr_df: pd.DataFrame,
    method: str,
    labels: Dict[str, str],
    include_top_pairs: bool = True,
) -> CorrelationMatrix:
    cols = list(corr_df.columns)
    matrix: List[List[Optional[float]]] = []
    for r in cols:
        row_vals = [_safe_float(corr_df.loc[r, c]) for c in cols]
        matrix.append(row_vals)

    top_pairs: List[Dict[str, Any]] = []
    if include_top_pairs:
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                val = _safe_float(corr_df.iloc[i, j])
                if val is not None:
                    strength = (
                        "Strong" if abs(val) >= 0.7 else "Moderate" if abs(val) >= 0.4 else "Weak"
                    )
                    direction = "positive" if val >= 0 else "negative"
                    top_pairs.append(
                        {
                            "col_a": cols[i],
                            "col_b": cols[j],
                            "label_a": labels.get(cols[i], cols[i]),
                            "label_b": labels.get(cols[j], cols[j]),
                            "value": val,
                            "summary": f"{strength} {direction} relationship ({val:+.2f})",
                        }
                    )
        top_pairs.sort(key=lambda x: abs(x["value"]), reverse=True)

    return CorrelationMatrix(
        method=method,
        columns=cols,
        labels=labels,
        matrix=matrix,
        top_pairs=top_pairs[:10],
        causation_note=CAUSATION_NOTE,
    )


def compute_statistics_summary(
    dataset_id: str,
    df: pd.DataFrame,
    schemas: List[ColumnSchema],
) -> StatisticsSummaryResponse:
    numeric_schemas = [s for s in schemas if s.effective_type == "numeric"]
    labels = {s.internal_id: s.original_name for s in numeric_schemas}

    descriptive: List[DescriptiveStatColumn] = []
    outliers: List[OutlierAnalysisColumn] = []
    conf_intervals: List[ConfidenceIntervalColumn] = []
    clean_num_df: Dict[str, pd.Series] = {}

    for s in numeric_schemas:
        raw = pd.to_numeric(df[s.internal_id], errors="coerce")
        missing = int(raw.isna().sum())
        num = raw.dropna()
        n = int(len(num))
        clean_num_df[s.internal_id] = raw

        if n == 0:
            descriptive.append(
                DescriptiveStatColumn(
                    column_id=s.internal_id,
                    original_name=s.original_name,
                    count=0,
                    missing=missing,
                    note="No valid numeric values available.",
                )
            )
            continue

        arr = num.to_numpy(dtype=float)
        q25, q50, q75 = np.percentile(arr, [25, 50, 75])
        iqr = q75 - q25
        min_v, max_v = float(np.min(arr)), float(np.max(arr))
        var_v = float(np.var(arr, ddof=1)) if n > 1 else 0.0
        std_v = float(np.std(arr, ddof=1)) if n > 1 else 0.0
        mode_vals = num.mode()
        mode_val = _safe_scalar(mode_vals.iloc[0]) if len(mode_vals) > 0 else None

        note = None
        skew_v = None
        kurt_v = None
        if n < 3 or std_v == 0:
            note = "Constant or fewer than 3 values; skewness and kurtosis are undefined."
        else:
            skew_v = _safe_float(stats.skew(arr, bias=False))
            kurt_v = _safe_float(stats.kurtosis(arr, bias=False))

        descriptive.append(
            DescriptiveStatColumn(
                column_id=s.internal_id,
                original_name=s.original_name,
                count=n,
                missing=missing,
                mean=_safe_float(np.mean(arr)),
                median=_safe_float(q50),
                mode=mode_val,
                min=_safe_float(min_v),
                max=_safe_float(max_v),
                range=_safe_float(max_v - min_v),
                variance=_safe_float(var_v),
                std=_safe_float(std_v),
                q25=_safe_float(q25),
                q50=_safe_float(q50),
                q75=_safe_float(q75),
                iqr=_safe_float(iqr),
                skewness=skew_v,
                kurtosis=kurt_v,
                note=note,
            )
        )

        # Outliers (IQR & Z-score)
        iqr_low = q25 - 1.5 * iqr
        iqr_high = q75 + 1.5 * iqr
        if n >= 4 and iqr > 0:
            iqr_mask = (arr < iqr_low) | (arr > iqr_high)
            iqr_outliers = arr[iqr_mask]
        else:
            iqr_outliers = np.array([])

        z_applicable = n >= 10 and std_v > 0
        if z_applicable:
            z_scores = np.abs((arr - np.mean(arr)) / std_v)
            z_count = int((z_scores > 3.0).sum())
            z_note = "Z-score (> 3 SD) applied; assumes roughly bell-shaped distribution."
        else:
            z_count = 0
            z_note = (
                "Z-score skipped: requires at least 10 observations with non-zero spread."
            )

        outliers.append(
            OutlierAnalysisColumn(
                column_id=s.internal_id,
                original_name=s.original_name,
                iqr_outlier_count=int(len(iqr_outliers)),
                iqr_lower_bound=_safe_float(iqr_low),
                iqr_upper_bound=_safe_float(iqr_high),
                zscore_outlier_count=z_count,
                zscore_applicable=z_applicable,
                zscore_note=z_note,
                sample_outliers=[_safe_float(v) for v in iqr_outliers[:6] if _safe_float(v) is not None],
            )
        )

        # 95% Confidence interval for mean
        if n >= 2 and std_v > 0:
            se = std_v / math.sqrt(n)
            t_crit = float(stats.t.ppf(0.975, df=n - 1))
            margin = t_crit * se
            mean_v = float(np.mean(arr))
            conf_intervals.append(
                ConfidenceIntervalColumn(
                    column_id=s.internal_id,
                    original_name=s.original_name,
                    n=n,
                    mean=_safe_float(mean_v),
                    ci_95_low=_safe_float(mean_v - margin),
                    ci_95_high=_safe_float(mean_v + margin),
                    margin_of_error=_safe_float(margin),
                    applicable=True,
                    assumptions=(
                        "95% t-interval assumes rows are independent observations and either n >= 30 "
                        "or the underlying distribution is roughly symmetric."
                    ),
                )
            )
        else:
            conf_intervals.append(
                ConfidenceIntervalColumn(
                    column_id=s.internal_id,
                    original_name=s.original_name,
                    n=n,
                    mean=_safe_float(np.mean(arr)),
                    applicable=False,
                    assumptions="Confidence interval unavailable: requires at least 2 observations with non-zero variation.",
                )
            )

    pearson_mat = spearman_mat = cov_mat = None
    valid_num_cols = [
        c for c, ser in clean_num_df.items() if ser.dropna().nunique() > 1 and ser.notna().sum() >= 3
    ]
    if len(valid_num_cols) >= 2:
        sub_df = pd.DataFrame({c: clean_num_df[c] for c in valid_num_cols})
        sub_labels = {c: labels[c] for c in valid_num_cols}
        pearson_mat = _matrix_from_df(sub_df.corr(method="pearson"), "pearson", sub_labels)
        spearman_mat = _matrix_from_df(sub_df.corr(method="spearman"), "spearman", sub_labels)
        cov_mat = _matrix_from_df(sub_df.cov(), "covariance", sub_labels, include_top_pairs=False)

    return StatisticsSummaryResponse(
        dataset_id=dataset_id,
        descriptive=descriptive,
        pearson_correlation=pearson_mat,
        spearman_correlation=spearman_mat,
        covariance=cov_mat,
        outliers=outliers,
        confidence_intervals=conf_intervals,
    )


def compute_crosstab(
    df: pd.DataFrame,
    schemas: List[ColumnSchema],
    row_col_id: str,
    col_col_id: str,
) -> CrosstabResponse:
    schema_map = {s.internal_id: s for s in schemas}
    if row_col_id not in schema_map or col_col_id not in schema_map:
        raise ValueError("Selected column was not found in this dataset.")
    if row_col_id == col_col_id:
        raise ValueError("Select two different columns for a crosstab comparison.")

    r_ser = df[row_col_id].fillna("(Missing)").astype(str)
    c_ser = df[col_col_id].fillna("(Missing)").astype(str)

    # Bound high cardinality safely to top 15 values
    top_r = r_ser.value_counts().head(15).index.tolist()
    top_c = c_ser.value_counts().head(15).index.tolist()
    r_bounded = r_ser.where(r_ser.isin(top_r), "Other")
    c_bounded = c_ser.where(c_ser.isin(top_c), "Other")

    ct = pd.crosstab(r_bounded, c_bounded)
    row_vals = [str(x) for x in ct.index.tolist()]
    col_vals = [str(x) for x in ct.columns.tolist()]
    counts = [[int(ct.iloc[i, j]) for j in range(len(col_vals))] for i in range(len(row_vals))]
    row_totals = [int(sum(r)) for r in counts]
    col_totals = [int(sum(counts[i][j] for i in range(len(row_vals)))) for j in range(len(col_vals))]

    return CrosstabResponse(
        row_label=schema_map[row_col_id].original_name,
        col_label=schema_map[col_col_id].original_name,
        row_values=row_vals,
        col_values=col_vals,
        counts=counts,
        row_totals=row_totals,
        col_totals=col_totals,
        grand_total=int(sum(row_totals)),
    )


def compute_linear_regression(
    df: pd.DataFrame,
    schemas: List[ColumnSchema],
    x_col_id: str,
    y_col_id: str,
) -> RegressionResponse:
    schema_map = {s.internal_id: s for s in schemas}
    if x_col_id not in schema_map or y_col_id not in schema_map:
        raise ValueError("Selected column was not found in this dataset.")
    if x_col_id == y_col_id:
        raise ValueError("Choose two different numeric columns for regression.")

    x_s = schema_map[x_col_id]
    y_s = schema_map[y_col_id]
    if x_s.effective_type != "numeric" or y_s.effective_type != "numeric":
        raise ValueError("Linear regression requires two numeric columns.")

    pair = pd.DataFrame(
        {
            "x": pd.to_numeric(df[x_col_id], errors="coerce"),
            "y": pd.to_numeric(df[y_col_id], errors="coerce"),
        }
    ).dropna()

    n = int(len(pair))
    if n < 3:
        return RegressionResponse(
            x_label=x_s.original_name,
            y_label=y_s.original_name,
            n_observations=n,
            interpretation="At least 3 paired numeric observations are required to fit a trend line.",
            warnings=["Insufficient paired observations."],
        )

    if pair["x"].nunique() <= 1:
        return RegressionResponse(
            x_label=x_s.original_name,
            y_label=y_s.original_name,
            n_observations=n,
            interpretation=f'"{x_s.original_name}" has only one unique value, so a slope cannot be estimated.',
            warnings=["Constant predictor column."],
        )

    res = stats.linregress(pair["x"].to_numpy(), pair["y"].to_numpy())
    r2 = float(res.rvalue ** 2)
    direction = "increases" if res.slope >= 0 else "decreases"
    fit_quality = "strong" if r2 >= 0.6 else "moderate" if r2 >= 0.25 else "weak"
    interp = (
        f'For every +1 unit change in "{x_s.original_name}", "{y_s.original_name}" '
        f"{direction} by {abs(res.slope):.3f} on average. "
        f'The linear model explains {r2 * 100:.1f}% of the variation ({fit_quality} fit; p = {res.pvalue:.4g}). '
        "This describes statistical association, not causation."
    )

    warnings: List[str] = []
    if n < 20:
        warnings.append("Small sample size (< 20 rows): interpret slope and p-value cautiously.")

    return RegressionResponse(
        x_label=x_s.original_name,
        y_label=y_s.original_name,
        n_observations=n,
        slope=_safe_float(res.slope),
        intercept=_safe_float(res.intercept),
        r_squared=_safe_float(r2),
        p_value=_safe_float(res.pvalue),
        std_err=_safe_float(res.stderr),
        interpretation=interp,
        warnings=warnings,
    )
