from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field
from app.schemas.query import FilterCondition

ChartType = Literal[
    "bar",
    "horizontal_bar",
    "line",
    "area",
    "scatter",
    "bubble",
    "histogram",
    "box",
    "violin",
    "heatmap",
    "treemap",
    "pie",
    "donut",
    "stacked_bar",
]

ChartAggregation = Literal["none", "count", "sum", "avg", "median", "min", "max"]


class ChartConfig(BaseModel):
    chart_type: ChartType
    x_column: Optional[str] = None
    y_column: Optional[str] = None
    size_column: Optional[str] = None
    color_column: Optional[str] = None
    aggregation: ChartAggregation = "none"
    filters: List[FilterCondition] = Field(default_factory=list)
    filter_logic: Literal["AND", "OR"] = "AND"
    sort_order: Literal["none", "asc", "desc"] = "none"
    title: Optional[str] = None
    x_label: Optional[str] = None
    y_label: Optional[str] = None
    show_legend: bool = True
    max_categories: int = Field(default=20, ge=2, le=50)
    max_points: int = Field(default=1500, ge=50, le=5000)


class ChartRecommendation(BaseModel):
    id: str
    title: str
    chart_type: ChartType
    reason: str
    score: float
    config: ChartConfig


class ChartRecommendationsResponse(BaseModel):
    dataset_id: str
    recommendations: List[ChartRecommendation]


class ChartRenderRequest(BaseModel):
    dataset_id: str
    config: ChartConfig


class ChartRenderResponse(BaseModel):
    data: List[Dict[str, Any]]
    layout: Dict[str, Any]
    warnings: List[str] = Field(default_factory=list)
    total_rows_used: int
    sampled: bool = False
