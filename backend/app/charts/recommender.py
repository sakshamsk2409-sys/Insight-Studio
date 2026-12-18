import math
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from app.analytics.schema_detector import _safe_float, _safe_scalar
from app.query.engine import apply_filters
from app.schemas.charts import (
    ChartConfig,
    ChartRecommendation,
    ChartRenderResponse,
)
from app.schemas.dataset import ColumnSchema

PURPLE_PALETTE = [
    "#854DFF",
    "#B99CFF",
    "#5B21B6",
    "#38BDF8",
    "#34D399",
    "#F472B6",
    "#FBBF24",
    "#A78BFA",
    "#60A5FA",
    "#FB7185",
]


def recommend_charts(dataset_id: str, df: pd.DataFrame, schemas: List[ColumnSchema]) -> List[ChartRecommendation]:
    recs: List[ChartRecommendation] = []
    num_cols = [s for s in schemas if s.effective_type == "numeric" and not s.possible_identifier and s.unique_count > 1]
    all_num = [s for s in schemas if s.effective_type == "numeric" and s.unique_count > 1]
    if not num_cols:
        num_cols = all_num

    cat_cols = [
        s for s in schemas
        if s.effective_type in ("categorical", "boolean")
        and not s.possible_identifier
        and 2 <= s.unique_count <= 25
    ]
    date_cols = [s for s in schemas if s.effective_type == "datetime" and s.unique_count >= 2]

    idx = 0

    # 1. Date + Numeric -> Line & Area
    if date_cols and num_cols:
        d = date_cols[0]
        n = num_cols[0]
        idx += 1
        recs.append(
            ChartRecommendation(
                id=f"rec_{idx}",
                title=f"{n.original_name} Trend Over {d.original_name}",
                chart_type="line",
                reason=f'"{d.original_name}" is a date/time column and "{n.original_name}" is numeric, making a line chart ideal for spotting trends over time.',
                score=0.96,
                config=ChartConfig(
                    chart_type="line",
                    x_column=d.internal_id,
                    y_column=n.internal_id,
                    aggregation="sum",
                    title=f"{n.original_name} Over Time",
                ),
            )
        )

    # 2. Category + Numeric -> Bar & Grouped Bar
    if cat_cols and num_cols:
        c = min(cat_cols, key=lambda x: abs(x.unique_count - 6))
        n = num_cols[0]
        idx += 1
        recs.append(
            ChartRecommendation(
                id=f"rec_{idx}",
                title=f"Total {n.original_name} by {c.original_name}",
                chart_type="bar",
                reason=f'"{c.original_name}" has {c.unique_count} clean categories, so a bar chart clearly compares {n.original_name} across groups.',
                score=0.94,
                config=ChartConfig(
                    chart_type="bar",
                    x_column=c.internal_id,
                    y_column=n.internal_id,
                    aggregation="sum",
                    sort_order="desc",
                    title=f"{n.original_name} by {c.original_name}",
                ),
            )
        )
        if len(cat_cols) >= 2:
            c2 = [x for x in cat_cols if x.internal_id != c.internal_id][0]
            if c2.unique_count <= 8:
                idx += 1
                recs.append(
                    ChartRecommendation(
                        id=f"rec_{idx}",
                        title=f"{n.original_name} by {c.original_name} & {c2.original_name}",
                        chart_type="stacked_bar",
                        reason=f'Combines two low-cardinality categories ("{c.original_name}" and "{c2.original_name}") to reveal composition.',
                        score=0.89,
                        config=ChartConfig(
                            chart_type="stacked_bar",
                            x_column=c.internal_id,
                            y_column=n.internal_id,
                            color_column=c2.internal_id,
                            aggregation="sum",
                            title=f"{n.original_name} Breakdown",
                        ),
                    )
                )

    # 3. Numeric + Numeric -> Scatter
    if len(num_cols) >= 2:
        n1, n2 = num_cols[0], num_cols[1]
        idx += 1
        recs.append(
            ChartRecommendation(
                id=f"rec_{idx}",
                title=f"{n1.original_name} vs {n2.original_name}",
                chart_type="scatter",
                reason=f'Both "{n1.original_name}" and "{n2.original_name}" are numeric, allowing a scatter plot to uncover correlation or clusters.',
                score=0.91,
                config=ChartConfig(
                    chart_type="scatter",
                    x_column=n1.internal_id,
                    y_column=n2.internal_id,
                    color_column=cat_cols[0].internal_id if cat_cols and cat_cols[0].unique_count <= 10 else None,
                    aggregation="none",
                    title=f"{n1.original_name} vs {n2.original_name}",
                ),
            )
        )

    # 4. Multiple Numeric -> Correlation Heatmap
    if len(num_cols) >= 3:
        idx += 1
        recs.append(
            ChartRecommendation(
                id=f"rec_{idx}",
                title="Numeric Correlation Heatmap",
                chart_type="heatmap",
                reason=f"Your dataset has {len(num_cols)} numeric columns; a correlation heatmap highlights strongly linked metrics at a glance.",
                score=0.88,
                config=ChartConfig(
                    chart_type="heatmap",
                    title="Correlation Matrix Heatmap",
                ),
            )
        )

    # 5. Single Numeric -> Histogram & Box
    if num_cols:
        n = num_cols[0]
        idx += 1
        recs.append(
            ChartRecommendation(
                id=f"rec_{idx}",
                title=f"Distribution of {n.original_name}",
                chart_type="histogram",
                reason=f'A histogram shows the spread, skewness, and typical range of "{n.original_name}".',
                score=0.85,
                config=ChartConfig(
                    chart_type="histogram",
                    x_column=n.internal_id,
                    title=f"{n.original_name} Distribution",
                ),
            )
        )
        if cat_cols:
            c = min(cat_cols, key=lambda x: abs(x.unique_count - 5))
            idx += 1
            recs.append(
                ChartRecommendation(
                    id=f"rec_{idx}",
                    title=f"{n.original_name} Spread by {c.original_name}",
                    chart_type="box",
                    reason=f'Box plots compare medians, spread, and outliers of "{n.original_name}" across "{c.original_name}".',
                    score=0.82,
                    config=ChartConfig(
                        chart_type="box",
                        x_column=c.internal_id,
                        y_column=n.internal_id,
                        title=f"{n.original_name} Outliers & Quartiles",
                    ),
                )
            )

    # 6. Category frequency & Donut (only when <= 7 categories)
    if cat_cols:
        c = min(cat_cols, key=lambda x: x.unique_count)
        idx += 1
        recs.append(
            ChartRecommendation(
                id=f"rec_{idx}",
                title=f"Record Count by {c.original_name}",
                chart_type="horizontal_bar",
                reason=f'Shows how records are distributed across "{c.original_name}" ({c.unique_count} categories).',
                score=0.8,
                config=ChartConfig(
                    chart_type="horizontal_bar",
                    x_column=c.internal_id,
                    aggregation="count",
                    sort_order="desc",
                    title=f"Count by {c.original_name}",
                ),
            )
        )
        if c.unique_count <= 7:
            idx += 1
            recs.append(
                ChartRecommendation(
                    id=f"rec_{idx}",
                    title=f"Share of {c.original_name}",
                    chart_type="donut",
                    reason=f'"{c.original_name}" has only {c.unique_count} categories, making a donut chart clean and easy to read.',
                    score=0.77,
                    config=ChartConfig(
                        chart_type="donut",
                        x_column=c.internal_id,
                        y_column=num_cols[0].internal_id if num_cols else None,
                        aggregation="sum" if num_cols else "count",
                        title=f"Share by {c.original_name}",
                    ),
                )
            )

    recs.sort(key=lambda r: r.score, reverse=True)
    return recs[:10]


def _base_layout(config: ChartConfig, default_title: str, x_title: str = "", y_title: str = "") -> Dict[str, Any]:
    return {
        "title": {
            "text": config.title or default_title,
            "font": {"color": "#FFFFFF", "size": 15, "family": "Inter, sans-serif"},
            "x": 0.02,
        },
        "paper_bgcolor": "#141414",
        "plot_bgcolor": "#141414",
        "font": {"color": "#A1A1AA", "family": "Inter, sans-serif", "size": 12},
        "colorway": PURPLE_PALETTE,
        "showlegend": config.show_legend,
        "legend": {
            "bgcolor": "rgba(20,20,20,0.6)",
            "bordercolor": "#303036",
            "borderwidth": 1,
            "font": {"color": "#FFFFFF", "size": 11},
        },
        "xaxis": {
            "title": {"text": config.x_label or x_title, "font": {"color": "#A1A1AA"}},
            "gridcolor": "#232329",
            "zerolinecolor": "#303036",
            "tickfont": {"color": "#A1A1AA"},
            "automargin": True,
        },
        "yaxis": {
            "title": {"text": config.y_label or y_title, "font": {"color": "#A1A1AA"}},
            "gridcolor": "#232329",
            "zerolinecolor": "#303036",
            "tickfont": {"color": "#A1A1AA"},
            "automargin": True,
        },
        "margin": {"l": 56, "r": 24, "t": 52, "b": 52},
        "autosize": True,
        "hoverlabel": {
            "bgcolor": "#1C1C20",
            "bordercolor": "#854DFF",
            "font": {"color": "#FFFFFF", "size": 12},
        },
    }


def _aggregate_series(df: pd.DataFrame, group_cols: List[str], y_col: Optional[str], agg: str) -> pd.DataFrame:
    work = df.copy()
    if agg == "count" or not y_col:
        return work.groupby(group_cols, dropna=False, as_index=False).size().rename(columns={"size": "_metric"})
    work[y_col] = pd.to_numeric(work[y_col], errors="coerce")
    work = work.dropna(subset=[y_col])
    if agg == "none":
        agg = "sum"
    pd_fn = {"sum": "sum", "avg": "mean", "median": "median", "min": "min", "max": "max"}.get(agg, "sum")
    return work.groupby(group_cols, dropna=False, as_index=False)[y_col].agg(pd_fn).rename(columns={y_col: "_metric"})


def render_chart_plotly(df: pd.DataFrame, schemas: List[ColumnSchema], config: ChartConfig) -> ChartRenderResponse:
    schema_map = {s.internal_id: s for s in schemas}
    warnings: List[str] = []
    work, _ = apply_filters(df, schema_map, config.filters, config.filter_logic)

    if len(work) == 0:
        raise ValueError("No rows match the active filters.")

    ct = config.chart_type
    x_col = config.x_column
    y_col = config.y_column
    color_col = config.color_column

    for cid in (x_col, y_col, color_col, config.size_column):
        if cid and cid not in schema_map:
            raise ValueError(f"Selected column '{cid}' does not exist in dataset.")

    x_label = schema_map[x_col].original_name if x_col else ""
    y_label = schema_map[y_col].original_name if y_col else ("Count" if config.aggregation == "count" else "")

    # Heatmap (correlation matrix across numeric columns, or 2-category pivot)
    if ct == "heatmap":
        num_schemas = [s for s in schemas if s.effective_type == "numeric" and s.unique_count > 1]
        if x_col and y_col and schema_map[x_col].effective_type != "numeric" and schema_map[y_col].effective_type != "numeric":
            # 2-category frequency heatmap
            ctab = pd.crosstab(
                work[x_col].fillna("(Missing)").astype(str),
                work[y_col].fillna("(Missing)").astype(str),
            )
            data = [{
                "type": "heatmap",
                "x": [str(c) for c in ctab.columns.tolist()[:20]],
                "y": [str(r) for r in ctab.index.tolist()[:20]],
                "z": ctab.iloc[:20, :20].values.tolist(),
                "colorscale": [[0, "#141414"], [0.5, "#5B21B6"], [1, "#B99CFF"]],
                "hovertemplate": "%{y} / %{x}: %{z}<extra></extra>",
            }]
            layout = _base_layout(config, f"{x_label} vs {y_label} Frequency", x_label, y_label)
            return ChartRenderResponse(data=data, layout=layout, warnings=warnings, total_rows_used=len(work))

        if len(num_schemas) < 2:
            raise ValueError("Correlation heatmap requires at least 2 numeric columns.")
        cols = [s.internal_id for s in num_schemas[:15]]
        num_df = pd.DataFrame({c: pd.to_numeric(work[c], errors="coerce") for c in cols})
        corr = num_df.corr().round(3)
        names = [schema_map[c].original_name for c in cols]
        z_vals = [[_safe_float(v) for v in row] for row in corr.values.tolist()]
        data = [{
            "type": "heatmap",
            "x": names,
            "y": names,
            "z": z_vals,
            "zmin": -1,
            "zmax": 1,
            "colorscale": [[0, "#38BDF8"], [0.5, "#1C1C20"], [1, "#854DFF"]],
            "hovertemplate": "%{y} × %{x}: %{z:.2f}<extra></extra>",
        }]
        layout = _base_layout(config, "Numeric Correlation Heatmap")
        return ChartRenderResponse(data=data, layout=layout, warnings=warnings, total_rows_used=len(work))

    # Histogram
    if ct == "histogram":
        target = x_col or y_col
        if not target or schema_map[target].effective_type != "numeric":
            raise ValueError("Histogram requires a numeric column on X.")
        vals = pd.to_numeric(work[target], errors="coerce").dropna()
        if len(vals) == 0:
            raise ValueError(f'Column "{schema_map[target].original_name}" has no valid numeric values.')
        dropped = len(work) - len(vals)
        if dropped > 0:
            warnings.append(f"Excluded {dropped} row(s) with missing or non-numeric values.")
        data = [{
            "type": "histogram",
            "x": vals.tolist(),
            "marker": {"color": "#854DFF", "line": {"color": "#B99CFF", "width": 1}},
            "opacity": 0.88,
        }]
        layout = _base_layout(config, f"Distribution of {schema_map[target].original_name}", schema_map[target].original_name, "Count")
        return ChartRenderResponse(data=data, layout=layout, warnings=warnings, total_rows_used=len(vals))

    # Box & Violin
    if ct in ("box", "violin"):
        target_y = y_col or x_col
        if not target_y or schema_map[target_y].effective_type != "numeric":
            raise ValueError(f"{ct.title()} plot requires a numeric Y column.")
        sub = work.copy()
        sub[target_y] = pd.to_numeric(sub[target_y], errors="coerce")
        sub = sub.dropna(subset=[target_y])
        if len(sub) == 0:
            raise ValueError("No valid numeric values to plot.")
        sampled = False
        if len(sub) > config.max_points:
            sub = sub.sample(n=config.max_points, random_state=42)
            sampled = True
            warnings.append(f"Sampled {config.max_points} rows for responsive rendering.")

        traces: List[Dict[str, Any]] = []
        group_col = x_col if (x_col and x_col != target_y) else None
        if group_col:
            top_cats = sub[group_col].fillna("(Missing)").astype(str).value_counts().head(config.max_categories).index.tolist()
            sub["_g"] = sub[group_col].fillna("(Missing)").astype(str)
            sub = sub[sub["_g"].isin(top_cats)]
            for i, cat in enumerate(top_cats):
                vals = sub[sub["_g"] == cat][target_y].tolist()
                trace: Dict[str, Any] = {
                    "type": ct,
                    "y": vals,
                    "name": cat,
                    "marker": {"color": PURPLE_PALETTE[i % len(PURPLE_PALETTE)]},
                }
                if ct == "violin":
                    trace["box"] = {"visible": True}
                traces.append(trace)
        else:
            trace = {
                "type": ct,
                "y": sub[target_y].tolist(),
                "name": schema_map[target_y].original_name,
                "marker": {"color": "#854DFF"},
            }
            if ct == "violin":
                trace["box"] = {"visible": True}
            traces.append(trace)

        layout = _base_layout(
            config,
            f"{schema_map[target_y].original_name} ({ct.title()})",
            schema_map[group_col].original_name if group_col else "",
            schema_map[target_y].original_name,
        )
        return ChartRenderResponse(data=traces, layout=layout, warnings=warnings, total_rows_used=len(sub), sampled=sampled)

    # Scatter & Bubble
    if ct in ("scatter", "bubble"):
        if not x_col or not y_col:
            raise ValueError(f"{ct.title()} chart requires both X and Y numeric columns.")
        if schema_map[x_col].effective_type != "numeric" or schema_map[y_col].effective_type != "numeric":
            raise ValueError(f"{ct.title()} chart requires numeric X and Y columns.")
        sub = work.copy()
        sub[x_col] = pd.to_numeric(sub[x_col], errors="coerce")
        sub[y_col] = pd.to_numeric(sub[y_col], errors="coerce")
        req_cols = [x_col, y_col]
        if ct == "bubble" and config.size_column:
            sub[config.size_column] = pd.to_numeric(sub[config.size_column], errors="coerce")
            req_cols.append(config.size_column)
        sub = sub.dropna(subset=req_cols)
        if len(sub) == 0:
            raise ValueError("No valid numeric pairs remain after removing missing values.")
        sampled = False
        if len(sub) > config.max_points:
            sub = sub.sample(n=config.max_points, random_state=42)
            sampled = True
            warnings.append(f"Sampled {config.max_points} points out of {len(work)} for smooth rendering.")

        traces = []
        if color_col:
            groups = sub[color_col].fillna("(Missing)").astype(str)
            top_g = groups.value_counts().head(10).index.tolist()
            sub["_c"] = groups.where(groups.isin(top_g), "Other")
            for i, gname in enumerate(sub["_c"].unique().tolist()):
                part = sub[sub["_c"] == gname]
                marker: Dict[str, Any] = {"color": PURPLE_PALETTE[i % len(PURPLE_PALETTE)], "opacity": 0.85}
                if ct == "bubble" and config.size_column:
                    sizes = part[config.size_column].clip(lower=1)
                    max_s = float(sizes.max()) or 1.0
                    marker["size"] = (sizes / max_s * 36 + 6).tolist()
                else:
                    marker["size"] = 8
                traces.append({
                    "type": "scatter",
                    "mode": "markers",
                    "name": str(gname),
                    "x": part[x_col].tolist(),
                    "y": part[y_col].tolist(),
                    "marker": marker,
                })
        else:
            marker = {"color": "#854DFF", "opacity": 0.82}
            if ct == "bubble" and config.size_column:
                sizes = sub[config.size_column].clip(lower=1)
                max_s = float(sizes.max()) or 1.0
                marker["size"] = (sizes / max_s * 36 + 6).tolist()
            else:
                marker["size"] = 8
            traces.append({
                "type": "scatter",
                "mode": "markers",
                "name": y_label,
                "x": sub[x_col].tolist(),
                "y": sub[y_col].tolist(),
                "marker": marker,
            })

        layout = _base_layout(config, f"{x_label} vs {y_label}", x_label, y_label)
        return ChartRenderResponse(data=traces, layout=layout, warnings=warnings, total_rows_used=len(sub), sampled=sampled)

    # Line & Area
    if ct in ("line", "area"):
        if not x_col or not y_col:
            raise ValueError(f"{ct.title()} chart requires both X and Y columns.")
        if schema_map[y_col].effective_type != "numeric":
            raise ValueError(f"{ct.title()} chart requires a numeric Y column.")

        sub = work.copy()
        if schema_map[x_col].effective_type == "datetime":
            sub["_x"] = pd.to_datetime(sub[x_col], errors="coerce", format="mixed")
            sub = sub.dropna(subset=["_x"])
            sub["_x_str"] = sub["_x"].dt.strftime("%Y-%m-%d")
            x_key = "_x_str"
        else:
            sub["_x_str"] = sub[x_col].fillna("(Missing)").astype(str)
            x_key = "_x_str"

        group_cols = [x_key] + ([color_col] if color_col else [])
        agg_mode = config.aggregation if config.aggregation != "none" else "sum"
        agg_df = _aggregate_series(sub, group_cols, y_col, agg_mode)
        agg_df = agg_df.sort_values(by=x_key, ascending=True)

        if len(agg_df) > config.max_points:
            agg_df = agg_df.iloc[:: max(1, len(agg_df) // config.max_points)]
            warnings.append("Downsampled series points for responsive rendering.")

        traces = []
        if color_col:
            top_c = agg_df[color_col].fillna("(Missing)").astype(str).value_counts().head(8).index.tolist()
            agg_df[color_col] = agg_df[color_col].fillna("(Missing)").astype(str)
            for i, cname in enumerate(top_c):
                part = agg_df[agg_df[color_col] == cname]
                tr: Dict[str, Any] = {
                    "type": "scatter",
                    "mode": "lines+markers",
                    "name": cname,
                    "x": part[x_key].tolist(),
                    "y": [round(float(v), 4) for v in part["_metric"].tolist()],
                    "line": {"color": PURPLE_PALETTE[i % len(PURPLE_PALETTE)], "width": 2.5},
                    "marker": {"size": 5},
                }
                if ct == "area":
                    tr["fill"] = "tozeroy"
                traces.append(tr)
        else:
            tr = {
                "type": "scatter",
                "mode": "lines+markers",
                "name": y_label,
                "x": agg_df[x_key].tolist(),
                "y": [round(float(v), 4) for v in agg_df["_metric"].tolist()],
                "line": {"color": "#854DFF", "width": 2.5},
                "marker": {"color": "#B99CFF", "size": 5},
            }
            if ct == "area":
                tr["fill"] = "tozeroy"
                tr["fillcolor"] = "rgba(133, 77, 255, 0.22)"
            traces.append(tr)

        layout = _base_layout(config, f"{y_label} over {x_label}", x_label, f"{agg_mode.title()} of {y_label}")
        return ChartRenderResponse(data=traces, layout=layout, warnings=warnings, total_rows_used=len(sub))

    # Pie, Donut, Treemap, Bar, Horizontal Bar, Stacked Bar
    if not x_col:
        raise ValueError("Select a categorical or grouping X column.")

    sub = work.copy()
    sub["_x"] = sub[x_col].fillna("(Missing)").astype(str)

    # Collapse excess categories beyond max_categories into "Other"
    counts = sub["_x"].value_counts()
    if len(counts) > config.max_categories:
        keep_cats = set(counts.head(config.max_categories - 1).index.tolist())
        sub["_x"] = sub["_x"].where(sub["_x"].isin(keep_cats), "Other")
        warnings.append(f"Grouped remaining categories beyond top {config.max_categories - 1} into 'Other'.")

    agg_mode = config.aggregation
    if not y_col:
        agg_mode = "count"
    elif agg_mode == "none":
        agg_mode = "sum" if schema_map[y_col].effective_type == "numeric" else "count"

    if agg_mode != "count" and y_col and schema_map[y_col].effective_type != "numeric":
        raise ValueError(f'Aggregation "{agg_mode}" requires a numeric Y column.')

    if ct in ("pie", "donut"):
        if sub["_x"].nunique() > 10:
            top7 = sub["_x"].value_counts().head(7).index.tolist()
            sub["_x"] = sub["_x"].where(sub["_x"].isin(top7), "Other")
            warnings.append("Limited pie/donut slices to top 7 categories + 'Other' for readability.")
        agg_df = _aggregate_series(sub, ["_x"], y_col, agg_mode)
        data = [{
            "type": "pie",
            "labels": agg_df["_x"].tolist(),
            "values": [round(float(v), 4) for v in agg_df["_metric"].tolist()],
            "hole": 0.52 if ct == "donut" else 0.0,
            "marker": {"colors": PURPLE_PALETTE},
            "textfont": {"color": "#FFFFFF"},
        }]
        layout = _base_layout(config, f"Share by {x_label}")
        layout.pop("xaxis", None)
        layout.pop("yaxis", None)
        return ChartRenderResponse(data=data, layout=layout, warnings=warnings, total_rows_used=len(sub))

    if ct == "treemap":
        agg_df = _aggregate_series(sub, ["_x"], y_col, agg_mode)
        agg_df = agg_df[agg_df["_metric"] > 0]
        if len(agg_df) == 0:
            raise ValueError("Treemap requires positive metric values.")
        data = [{
            "type": "treemap",
            "labels": agg_df["_x"].tolist(),
            "parents": [""] * len(agg_df),
            "values": [round(float(v), 4) for v in agg_df["_metric"].tolist()],
            "marker": {"colors": PURPLE_PALETTE},
            "textinfo": "label+value+percent root",
        }]
        layout = _base_layout(config, f"{y_label or 'Count'} by {x_label}")
        layout.pop("xaxis", None)
        layout.pop("yaxis", None)
        return ChartRenderResponse(data=data, layout=layout, warnings=warnings, total_rows_used=len(sub))

    # Bar / Horizontal Bar / Stacked Bar
    if color_col and color_col != x_col:
        sub["_c"] = sub[color_col].fillna("(Missing)").astype(str)
        top_c = sub["_c"].value_counts().head(10).index.tolist()
        sub["_c"] = sub["_c"].where(sub["_c"].isin(top_c), "Other")
        agg_df = _aggregate_series(sub, ["_x", "_c"], y_col, agg_mode)
        traces = []
        for i, cname in enumerate(agg_df["_c"].unique().tolist()):
            part = agg_df[agg_df["_c"] == cname]
            if ct == "horizontal_bar":
                traces.append({
                    "type": "bar",
                    "orientation": "h",
                    "name": str(cname),
                    "y": part["_x"].tolist(),
                    "x": [round(float(v), 4) for v in part["_metric"].tolist()],
                    "marker": {"color": PURPLE_PALETTE[i % len(PURPLE_PALETTE)]},
                })
            else:
                traces.append({
                    "type": "bar",
                    "name": str(cname),
                    "x": part["_x"].tolist(),
                    "y": [round(float(v), 4) for v in part["_metric"].tolist()],
                    "marker": {"color": PURPLE_PALETTE[i % len(PURPLE_PALETTE)]},
                })
        layout = _base_layout(
            config,
            f"{y_label or 'Count'} by {x_label}",
            x_label if ct != "horizontal_bar" else (y_label or "Count"),
            (y_label or "Count") if ct != "horizontal_bar" else x_label,
        )
        layout["barmode"] = "stack" if ct == "stacked_bar" else "group"
        return ChartRenderResponse(data=traces, layout=layout, warnings=warnings, total_rows_used=len(sub))

    agg_df = _aggregate_series(sub, ["_x"], y_col, agg_mode)
    if config.sort_order == "desc":
        agg_df = agg_df.sort_values(by="_metric", ascending=False)
    elif config.sort_order == "asc":
        agg_df = agg_df.sort_values(by="_metric", ascending=True)

    metric_label = "Count" if agg_mode == "count" else f"{agg_mode.title()} of {y_label}"
    if ct == "horizontal_bar":
        agg_df = agg_df.iloc[::-1]
        data = [{
            "type": "bar",
            "orientation": "h",
            "y": agg_df["_x"].tolist(),
            "x": [round(float(v), 4) for v in agg_df["_metric"].tolist()],
            "marker": {"color": "#854DFF"},
        }]
        layout = _base_layout(config, f"{metric_label} by {x_label}", metric_label, x_label)
    else:
        data = [{
            "type": "bar",
            "x": agg_df["_x"].tolist(),
            "y": [round(float(v), 4) for v in agg_df["_metric"].tolist()],
            "marker": {"color": "#854DFF"},
        }]
        layout = _base_layout(config, f"{metric_label} by {x_label}", x_label, metric_label)

    return ChartRenderResponse(data=data, layout=layout, warnings=warnings, total_rows_used=len(sub))
