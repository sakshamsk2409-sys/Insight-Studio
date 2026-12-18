from fastapi import APIRouter, Depends, HTTPException
from app.analytics.statistics import (
    compute_crosstab,
    compute_linear_regression,
    compute_statistics_summary,
)
from app.api.deps import get_dataset_service
from app.schemas.stats import (
    CrosstabRequest,
    CrosstabResponse,
    RegressionRequest,
    RegressionResponse,
    StatisticsSummaryResponse,
)
from app.services.dataset_service import DatasetService

router = APIRouter(prefix="/api/datasets/{dataset_id}/statistics", tags=["statistics"])


@router.get("", response_model=StatisticsSummaryResponse)
def get_statistics(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> StatisticsSummaryResponse:
    cached = service.cache.get(dataset_id, "statistics")
    if cached is not None:
        return cached
    try:
        df, schemas, _ = service.load_working_df(dataset_id)
        res = compute_statistics_summary(dataset_id, df, schemas)
        service.cache.set(dataset_id, "statistics", res)
        return res
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/crosstab", response_model=CrosstabResponse)
def run_crosstab(
    dataset_id: str,
    body: CrosstabRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> CrosstabResponse:
    try:
        df, schemas, _ = service.load_working_df(dataset_id)
        return compute_crosstab(df, schemas, body.row_column_id, body.col_column_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/regression", response_model=RegressionResponse)
def run_regression(
    dataset_id: str,
    body: RegressionRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> RegressionResponse:
    try:
        df, schemas, _ = service.load_working_df(dataset_id)
        return compute_linear_regression(df, schemas, body.x_column_id, body.y_column_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
