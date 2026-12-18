import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.deps import get_dataset_service
from app.schemas.dashboard import (
    DashboardCreateRequest,
    DashboardRecord,
    DashboardUpdateRequest,
)
from app.services.dataset_service import DatasetService

router = APIRouter(prefix="/api/dashboards", tags=["dashboards"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.get("", response_model=List[DashboardRecord])
def list_dashboards(
    dataset_id: Optional[str] = Query(default=None),
    service: DatasetService = Depends(get_dataset_service),
) -> List[DashboardRecord]:
    return [DashboardRecord(**d) for d in service.metadata.list_dashboards(dataset_id=dataset_id)]


@router.post("", response_model=DashboardRecord)
def create_dashboard(
    body: DashboardCreateRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> DashboardRecord:
    try:
        service._require_record(body.dataset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    now = _now()
    dash_id = str(uuid.uuid4())
    payload = {
        "id": dash_id,
        "name": body.name.strip(),
        "description": body.description.strip(),
        "dataset_id": body.dataset_id,
        "global_filters": [f.model_dump() for f in body.global_filters],
        "charts": [c.model_dump() for c in body.charts],
        "created_at": now,
        "updated_at": now,
    }
    service.metadata.save_dashboard(payload)
    saved = service.metadata.get_dashboard(dash_id)
    assert saved is not None
    return DashboardRecord(**saved)


@router.get("/{dashboard_id}", response_model=DashboardRecord)
def get_dashboard(
    dashboard_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> DashboardRecord:
    found = service.metadata.get_dashboard(dashboard_id)
    if not found:
        raise HTTPException(status_code=404, detail="Dashboard not found.")
    return DashboardRecord(**found)


@router.put("/{dashboard_id}", response_model=DashboardRecord)
def update_dashboard(
    dashboard_id: str,
    body: DashboardUpdateRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> DashboardRecord:
    found = service.metadata.get_dashboard(dashboard_id)
    if not found:
        raise HTTPException(status_code=404, detail="Dashboard not found.")

    if body.name is not None:
        found["name"] = body.name.strip()
    if body.description is not None:
        found["description"] = body.description.strip()
    if body.global_filters is not None:
        found["global_filters"] = [f.model_dump() for f in body.global_filters]
    if body.charts is not None:
        found["charts"] = [c.model_dump() for c in body.charts]
    found["updated_at"] = _now()
    service.metadata.save_dashboard(found)
    updated = service.metadata.get_dashboard(dashboard_id)
    assert updated is not None
    return DashboardRecord(**updated)


@router.delete("/{dashboard_id}")
def delete_dashboard(
    dashboard_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> dict:
    deleted = service.metadata.delete_dashboard(dashboard_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Dashboard not found.")
    return {"deleted": True, "dashboard_id": dashboard_id}
