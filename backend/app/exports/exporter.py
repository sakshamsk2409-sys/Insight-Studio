import html
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import pandas as pd
from fpdf import FPDF, XPos, YPos
from app.analytics.data_quality import inspect_data_quality
from app.analytics.profiler import build_dataset_overview
from app.analytics.statistics import compute_statistics_summary
from app.query.engine import apply_filters
from app.schemas.dataset import ColumnSchema
from app.schemas.query import FilterCondition


def export_csv_bytes(
    df: pd.DataFrame,
    schemas: List[ColumnSchema],
    filters: Optional[List[FilterCondition]] = None,
    filter_logic: str = "AND",
) -> bytes:
    schema_map = {s.internal_id: s for s in schemas}
    out_df = df.copy()
    if filters:
        out_df, _ = apply_filters(out_df, schema_map, filters, filter_logic)
    rename_map = {s.internal_id: s.original_name for s in schemas if s.internal_id in out_df.columns}
    out_df = out_df.rename(columns=rename_map)
    return out_df.to_csv(index=False).encode("utf-8")


def build_summary_payload(
    dataset_id: str,
    name: str,
    df: pd.DataFrame,
    schemas: List[ColumnSchema],
    filters: Optional[List[FilterCondition]] = None,
    filter_logic: str = "AND",
    selected_charts: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    schema_map = {s.internal_id: s for s in schemas}
    work_df = df
    applied_filter_descriptions: List[str] = []
    if filters:
        work_df, applied_filter_descriptions = apply_filters(df, schema_map, filters, filter_logic)

    overview = build_dataset_overview(dataset_id, name, work_df, schemas)
    quality = inspect_data_quality(dataset_id, work_df, schemas)
    stats = compute_statistics_summary(dataset_id, work_df, schemas)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_id": dataset_id,
        "dataset_name": name,
        "applied_filters": applied_filter_descriptions,
        "overview": overview.model_dump(),
        "schema": [s.model_dump() for s in schemas],
        "quality": quality.model_dump(),
        "statistics": stats.model_dump(),
        "selected_charts": selected_charts or [],
    }


def export_html_report(payload: Dict[str, Any]) -> bytes:
    ov = payload["overview"]
    qual = payload["quality"]
    stats = payload["statistics"]
    filters = payload["applied_filters"]
    charts = payload.get("selected_charts", [])

    esc = html.escape
    filter_html = (
        "<ul>" + "".join(f"<li>{esc(f)}</li>" for f in filters) + "</ul>"
        if filters
        else "<p>None (full working dataset)</p>"
    )

    stat_rows = "".join(
        f"""<tr>
            <td>{esc(str(d['original_name']))}</td>
            <td>{d['count']}</td>
            <td>{d.get('mean', '-')}</td>
            <td>{d.get('median', '-')}</td>
            <td>{d.get('std', '-')}</td>
            <td>{d.get('min', '-')}</td>
            <td>{d.get('max', '-')}</td>
        </tr>"""
        for d in stats.get("descriptive", [])
    )

    qual_rows = "".join(
        f"""<tr>
            <td>{esc(str(c['original_name']))}</td>
            <td>{esc(str(c['effective_type']))}</td>
            <td>{c['missing_count']} ({c['missing_pct']}%)</td>
            <td>{c['unique_count']}</td>
            <td>{c['outlier_count']}</td>
        </tr>"""
        for c in qual.get("columns", [])
    )

    chart_items = "".join(
        f"<li><strong>{esc(str(ch.get('title', 'Chart')))}</strong> ({esc(str(ch.get('chart_type', '')))})</li>"
        for ch in charts
    ) or "<li>No saved chart selections included.</li>"

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Insight Studio Report — {esc(payload['dataset_name'])}</title>
<style>
  body {{ font-family: Inter, system-ui, sans-serif; margin: 32px; color: #111827; background: #ffffff; line-height: 1.5; }}
  h1, h2 {{ color: #111827; margin-bottom: 8px; }}
  .meta {{ color: #4b5563; font-size: 13px; margin-bottom: 24px; }}
  .grid {{ display: grid; grid-template-columns: repeat(4, minmax(140px, 1fr)); gap: 12px; margin-bottom: 24px; }}
  .kpi {{ border: 1px solid #e5e7eb; border-radius: 8px; padding: 12px; background: #f9fafb; }}
  .kpi .label {{ font-size: 12px; color: #6b7280; }}
  .kpi .val {{ font-size: 20px; font-weight: 700; color: #5b21b6; }}
  table {{ width: 100%; border-collapse: collapse; margin: 12px 0 24px; font-size: 13px; }}
  th, td {{ border: 1px solid #e5e7eb; padding: 8px 10px; text-align: left; }}
  th {{ background: #f3f4f6; font-weight: 600; }}
  @media print {{ body {{ margin: 16px; }} }}
</style>
</head>
<body>
  <h1>Insight Studio — Analytics Report</h1>
  <div class="meta">Dataset: <strong>{esc(payload['dataset_name'])}</strong> | Generated: {esc(payload['generated_at'])}</div>

  <h2>1. Dataset Overview</h2>
  <div class="grid">
    <div class="kpi"><div class="label">Rows</div><div class="val">{ov['row_count']}</div></div>
    <div class="kpi"><div class="label">Columns</div><div class="val">{ov['column_count']}</div></div>
    <div class="kpi"><div class="label">Missing Cells</div><div class="val">{ov['total_missing_cells']} ({ov['missing_cells_pct']}%)</div></div>
    <div class="kpi"><div class="label">Duplicate Rows</div><div class="val">{ov['duplicate_rows']}</div></div>
  </div>

  <h2>2. Applied Filters</h2>
  {filter_html}

  <h2>3. Data Quality Findings</h2>
  <p>Constant columns: {esc(', '.join(qual['constant_columns']) or 'None')} | High-cardinality: {esc(', '.join(qual['high_cardinality_columns']) or 'None')}</p>
  <table>
    <thead><tr><th>Column</th><th>Type</th><th>Missing</th><th>Unique</th><th>Outliers (IQR)</th></tr></thead>
    <tbody>{qual_rows}</tbody>
  </table>

  <h2>4. Descriptive Statistics</h2>
  <table>
    <thead><tr><th>Column</th><th>Count</th><th>Mean</th><th>Median</th><th>Std Dev</th><th>Min</th><th>Max</th></tr></thead>
    <tbody>{stat_rows or '<tr><td colspan="7">No numeric columns available.</td></tr>'}</tbody>
  </table>

  <h2>5. Selected Charts</h2>
  <ul>{chart_items}</ul>
</body>
</html>"""
    return html_doc.encode("utf-8")


def _pdf_safe(text: Any) -> str:
    return str(text).encode("latin-1", "replace").decode("latin-1")


def export_pdf_report(payload: Dict[str, Any]) -> bytes:
    ov = payload["overview"]
    qual = payload["quality"]
    stats = payload["statistics"]
    filters = payload["applied_filters"]
    charts = payload.get("selected_charts", [])

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, _pdf_safe(f"Insight Studio Report: {payload['dataset_name']}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, _pdf_safe(f"Generated: {payload['generated_at']}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "1. Dataset Overview", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        6,
        _pdf_safe(
            f"Rows: {ov['row_count']} | Columns: {ov['column_count']} | "
            f"Missing: {ov['total_missing_cells']} ({ov['missing_cells_pct']}%) | Duplicates: {ov['duplicate_rows']}"
        ),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "2. Applied Filters", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    if filters:
        for f in filters:
            pdf.cell(0, 6, _pdf_safe(f"- {f}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.cell(0, 6, "None (full working dataset)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "3. Data Quality Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    for col in qual.get("columns", [])[:25]:
        pdf.cell(
            0,
            5,
            _pdf_safe(
                f"{col['original_name']} [{col['effective_type']}]: missing {col['missing_count']} ({col['missing_pct']}%), "
                f"unique {col['unique_count']}, outliers {col['outlier_count']}"
            ),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "4. Descriptive Statistics", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    desc = stats.get("descriptive", [])
    if desc:
        for d in desc[:20]:
            pdf.cell(
                0,
                5,
                _pdf_safe(
                    f"{d['original_name']}: n={d['count']}, mean={d.get('mean')}, median={d.get('median')}, "
                    f"std={d.get('std')}, min={d.get('min')}, max={d.get('max')}"
                ),
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
    else:
        pdf.cell(0, 5, "No numeric columns available.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "5. Selected Charts", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    if charts:
        for ch in charts[:15]:
            pdf.cell(0, 5, _pdf_safe(f"- {ch.get('title', 'Chart')} ({ch.get('chart_type', '')})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.cell(0, 5, "No saved chart selections included.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    return bytes(pdf.output())
