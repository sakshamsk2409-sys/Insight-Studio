from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

FilterOperator = Literal[
    "eq",
    "neq",
    "gt",
    "gte",
    "lt",
    "lte",
    "contains",
    "starts_with",
    "ends_with",
    "in_list",
    "between",
    "is_missing",
    "is_not_missing",
]

AggregationFunc = Literal[
    "count",
    "sum",
    "avg",
    "median",
    "min",
    "max",
    "std",
    "nunique",
]


class FilterCondition(BaseModel):
    column_id: str
    operator: FilterOperator
    value: Optional[Any] = None
    value_to: Optional[Any] = None


class AggregationSpec(BaseModel):
    column_id: str
    func: AggregationFunc
    alias: Optional[str] = None


class SortSpec(BaseModel):
    column_id: str
    direction: Literal["asc", "desc"] = "asc"


class StructuredQueryRequest(BaseModel):
    dataset_id: str
    columns: List[str] = Field(default_factory=list)
    filters: List[FilterCondition] = Field(default_factory=list)
    filter_logic: Literal["AND", "OR"] = "AND"
    group_by: List[str] = Field(default_factory=list)
    aggregations: List[AggregationSpec] = Field(default_factory=list)
    sort_by: List[SortSpec] = Field(default_factory=list)
    limit: int = Field(default=100, ge=1, le=5000)


class StructuredQueryResponse(BaseModel):
    summary_english: str
    columns: List[str]
    column_labels: Dict[str, str]
    rows: List[Dict[str, Any]]
    matching_rows: int
    returned_rows: int
    execution_ms: float
    suggested_chart: Optional[Dict[str, Any]] = None


class NLQueryRequest(BaseModel):
    dataset_id: str
    prompt: str = Field(..., min_length=1, max_length=500)


class NLDisambiguationOption(BaseModel):
    label: str
    column_id: Optional[str] = None
    operation: Optional[str] = None


class NLQueryParseResponse(BaseModel):
    understood: bool
    ambiguous: bool = False
    confidence: float = 0.0
    explanation: str
    provider: str = "local_rule_based"
    structured_query: Optional[StructuredQueryRequest] = None
    clarification_prompt: Optional[str] = None
    options: List[NLDisambiguationOption] = Field(default_factory=list)
    unsupported_reason: Optional[str] = None
