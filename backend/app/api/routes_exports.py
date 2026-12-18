import json
from typing import Any, Dict, List, Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from app.api.deps import get_dataset_service
from app.exports.exporter import (
    build_summary_payload,
    export_csv_bytes,
    export_html_report,
    export_pdf_report,
)
from app.schemas.query import FilterCondition
from app.services.dataset_service import DatasetService

router = APIRouter(prefix="/api/datasets/{dataset_id}/export", tags=["exports"])


class ExportRequest(BaseModel):
    filters: List[FilterCondition] = Field(default_factory=list)
    filter_logic: Literal["AND", "OR"] = "AND"
    selected_charts: List[Dict[str, Any]] = Field(default_factory=list)


@router.post("/csv")
def export_csv(
    dataset_id: str,
    body: ExportRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> Response:
    try:
        record = service._require_record(dataset_id)
        df, schemas, _ = service.load_working_df(dataset_id)
        content = export_csv_bytes(df, schemas, filters=body.filters, filter_logic=body.filter_logic)
        suffix = "filtered" if body.filters else "cleaned"
        safe_stem = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in record["name"])
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_stem}_{suffix}.csv"'},
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/json")
def export_json(
    dataset_id: str,
    body: ExportRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> Response:
    try:
        record = service._require_record(dataset_id)
        df, schemas, _ = service.load_working_df(dataset_id)
        payload = build_summary_payload(
            dataset_id=dataset_id,
            name=record["name"],
            df=df,
            schemas=schemas,
            filters=body.filters,
            filter_logic=body.filter_logic,
            selected_charts=body.selected_charts,
        )
        safe_stem = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in record["name"])
        return Response(
            content=json.dumps(payload, indent=2).encode("utf-8"),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_stem}_summary.json"'},
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/html")
def export_html(
    dataset_id: str,
    body: ExportRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> Response:
    try:
        record = service._require_record(dataset_id)
        df, schemas, _ = service.load_working_df(dataset_id)
        payload = build_summary_payload(
            dataset_id=dataset_id,
            name=record["name"],
            df=df,
            schemas=schemas,
            filters=body.filters,
            filter_logic=body.filter_logic,
            selected_charts=body.selected_charts,
        )
        content = export_html_report(payload)
        safe_stem = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in record["name"])
        return Response(
            content=content,
            media_type="text/html; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_stem}_report.html"'},
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/pdf")
def export_pdf(
    dataset_id: str,
    body: ExportRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> Response:
    try:
        record = service._require_record(dataset_id)
        df, schemas, _ = service.load_working_df(dataset_id)
        payload = build_summary_payload(
            dataset_id=dataset_id,
            name=record["name"],
            df=df,
            schemas=schemas,
            filters=body.filters,
            filter_logic=body.filter_logic,
            selected_charts=body.selected_charts,
        )
        content = export_pdf_report(payload)
        safe_stem = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in record["name"])
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{safe_stem}_report.pdf"'},
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
