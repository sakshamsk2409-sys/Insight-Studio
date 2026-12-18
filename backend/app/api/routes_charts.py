from fastapi import APIRouter, Depends, HTTPException
from app.api.deps import get_dataset_service
from app.charts.recommender import recommend_charts, render_chart_plotly
from app.schemas.charts import (
    ChartRecommendationsResponse,
    ChartRenderRequest,
    ChartRenderResponse,
)
from app.services.dataset_service import DatasetService

router = APIRouter(tags=["charts"])


@router.get("/api/datasets/{dataset_id}/charts/recommendations", response_model=ChartRecommendationsResponse)
def get_chart_recommendations(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
) -> ChartRecommendationsResponse:
    try:
        df, schemas, _ = service.load_working_df(dataset_id)
        recs = recommend_charts(dataset_id, df, schemas)
        return ChartRecommendationsResponse(dataset_id=dataset_id, recommendations=recs)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/charts/render", response_model=ChartRenderResponse)
def render_chart(
    body: ChartRenderRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> ChartRenderResponse:
    try:
        df, schemas, _ = service.load_working_df(body.dataset_id)
        return render_chart_plotly(df, schemas, body.config)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
