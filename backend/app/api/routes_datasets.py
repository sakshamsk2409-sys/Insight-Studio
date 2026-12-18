from pathlib import Path
from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from app.analytics.csv_ingestion import CSVValidationError
from app.api.deps import get_dataset_service
from app.config import PROJECT_ROOT
from app.schemas.dataset import (
    ConfirmConversionsRequest,
    DatasetDetailResponse,
    DatasetMetadata,
    DatasetOverview,
    DatasetPreviewResponse,
    DatasetUploadResponse,
    TypeOverrideRequest,
)
from app.services.dataset_service import DatasetService

router = APIRouter(prefix="/api/datasets", tags=["datasets"])
SAMPLE_DIR = (PROJECT_ROOT / "sample_data").resolve()


@router.get("/samples", response_model=List[str])
def list_sample_datasets() -> List[str]:
    if not SAMPLE_DIR.exists():
        return []
    return sorted(p.name for p in SAMPLE_DIR.glob("*.csv"))


@router.post("/load-sample/{sample_name}", response_model=DatasetUploadResponse)
def load_sample_dataset(
    sample_name: str,
    service: DatasetService = Depends(get_dataset_service),
) -> DatasetUploadResponse:
    safe_name = Path(sample_name).name
    if safe_name != sample_name or not safe_name.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Invalid sample dataset name.")
    target = (SAMPLE_DIR / safe_name).resolve()
    if target.parent != SAMPLE_DIR or not target.exists():
        raise HTTPException(status_code=404, detail="Sample dataset not found.")
    try:
        return service.upload_csv(safe_name, target.read_bytes())
    except CSVValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/upload", response_model=DatasetUploadResponse)
async def upload_dataset(
    file: UploadFile = File(...),
    service: DatasetService = Depends(get_dataset_service),
) -> DatasetUploadResponse:
    try:
        raw_bytes = await file.read()
        return service.upload_csv(file.filename or "uploaded.csv", raw_bytes)
    except CSVValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("", response_model=List[DatasetMetadata])
def list_datasets(service: DatasetService = Depends(get_dataset_service)) -> List[DatasetMetadata]:
    return service.list_datasets()


@router.get("/{dataset_id}", response_model=DatasetDetailResponse)
def get_dataset(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> DatasetDetailResponse:
    try:
        return service.get_dataset_detail(dataset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{dataset_id}/confirm-conversions", response_model=DatasetDetailResponse)
def confirm_conversions(
    dataset_id: str,
    body: ConfirmConversionsRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> DatasetDetailResponse:
    try:
        return service.confirm_conversions(dataset_id, body.decisions)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{dataset_id}/override-type", response_model=DatasetDetailResponse)
def override_type(
    dataset_id: str,
    body: TypeOverrideRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> DatasetDetailResponse:
    try:
        return service.override_column_type(dataset_id, body.column_id, body.new_type)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{dataset_id}/overview", response_model=DatasetOverview)
def get_overview(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> DatasetOverview:
    try:
        return service.get_overview(dataset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{dataset_id}/preview", response_model=DatasetPreviewResponse)
def get_preview(
    dataset_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=200),
    mode: Literal["page", "head", "tail"] = Query(default="page"),
    search: Optional[str] = Query(default=None),
    sort_by: Optional[str] = Query(default=None),
    sort_dir: Literal["asc", "desc"] = Query(default="asc"),
    service: DatasetService = Depends(get_dataset_service),
) -> DatasetPreviewResponse:
    try:
        return service.get_preview(
            dataset_id=dataset_id,
            page=page,
            page_size=page_size,
            mode=mode,
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{dataset_id}")
def delete_dataset(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> dict:
    try:
        service.delete_dataset(dataset_id)
        return {"deleted": True, "dataset_id": dataset_id}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
