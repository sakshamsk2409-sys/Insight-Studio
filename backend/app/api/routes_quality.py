from typing import List
from fastapi import APIRouter, Depends, HTTPException
from app.analytics.data_quality import (
    inspect_data_quality,
    preview_or_apply_transform,
    reset_to_original,
    undo_last_transform,
)
from app.api.deps import get_dataset_service
from app.schemas.quality import (
    OperationHistoryEntry,
    QualityReport,
    TransformRequest,
    TransformResponse,
)
from app.services.dataset_service import DatasetService

router = APIRouter(prefix="/api/datasets/{dataset_id}", tags=["quality"])


@router.get("/quality", response_model=QualityReport)
def get_quality_report(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> QualityReport:
    cached = service.cache.get(dataset_id, "quality")
    if cached is not None:
        return cached
    try:
        df, schemas, _ = service.load_working_df(dataset_id)
        report = inspect_data_quality(dataset_id, df, schemas)
        service.cache.set(dataset_id, "quality", report)
        return report
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/history", response_model=List[OperationHistoryEntry])
def get_operation_history(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> List[OperationHistoryEntry]:
    try:
        service._require_record(dataset_id)
        return [OperationHistoryEntry(**h) for h in service.metadata.get_operations(dataset_id)]
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/transform", response_model=TransformResponse)
def apply_transformation(
    dataset_id: str,
    body: TransformRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> TransformResponse:
    try:
        return preview_or_apply_transform(service, dataset_id, body)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/undo", response_model=List[OperationHistoryEntry])
def undo_transformation(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> List[OperationHistoryEntry]:
    try:
        service._require_record(dataset_id)
        return undo_last_transform(service, dataset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/reset", response_model=List[OperationHistoryEntry])
def reset_dataset(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> List[OperationHistoryEntry]:
    try:
        return reset_to_original(service, dataset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
