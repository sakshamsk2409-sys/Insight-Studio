from typing import List, Optional
from pydantic import BaseModel, Field
from app.schemas.charts import ChartConfig
from app.schemas.query import FilterCondition


class DashboardChartItem(BaseModel):
    id: str
    title: str
    config: ChartConfig
    width: str = "half"  # "half" or "full"


class DashboardCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str = ""
    dataset_id: str
    global_filters: List[FilterCondition] = Field(default_factory=list)
    charts: List[DashboardChartItem] = Field(default_factory=list)


class DashboardUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = None
    global_filters: Optional[List[FilterCondition]] = None
    charts: Optional[List[DashboardChartItem]] = None


class DashboardRecord(BaseModel):
    id: str
    name: str
    description: str
    dataset_id: str
    dataset_name: Optional[str] = None
    global_filters: List[FilterCondition] = Field(default_factory=list)
    charts: List[DashboardChartItem] = Field(default_factory=list)
    created_at: str
    updated_at: str
