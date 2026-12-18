from fastapi import APIRouter, Depends, HTTPException
from app.api.deps import get_dataset_service
from app.query.engine import execute_structured_query
from app.query.nl_parser import get_nl_provider
from app.schemas.query import (
    NLQueryParseResponse,
    NLQueryRequest,
    StructuredQueryRequest,
    StructuredQueryResponse,
)
from app.services.dataset_service import DatasetService

router = APIRouter(prefix="/api/query", tags=["query"])


@router.post("/run", response_model=StructuredQueryResponse)
def run_structured_query(
    body: StructuredQueryRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> StructuredQueryResponse:
    try:
        df, schemas, _ = service.load_working_df(body.dataset_id)
        return execute_structured_query(df, schemas, body)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/parse-nl", response_model=NLQueryParseResponse)
def parse_natural_language(
    body: NLQueryRequest,
    service: DatasetService = Depends(get_dataset_service),
) -> NLQueryParseResponse:
    try:
        detail = service.get_dataset_detail(body.dataset_id)
        provider = get_nl_provider()
        return provider.parse(body.dataset_id, body.prompt, detail.columns)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
