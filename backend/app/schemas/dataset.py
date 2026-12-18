from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

ColumnType = Literal["numeric", "categorical", "boolean", "datetime", "text"]


class AmbiguousConversion(BaseModel):
    column_id: str
    original_name: str
    detected_issue: str
    suggested_type: ColumnType
    parseable_ratio: float
    sample_problem_values: List[str] = Field(default_factory=list)


class ColumnSchema(BaseModel):
    original_name: str
    internal_id: str
    inferred_type: ColumnType
    effective_type: ColumnType
    pandas_dtype: str
    possible_identifier: bool = False
    missing_count: int = 0
    missing_pct: float = 0.0
    unique_count: int = 0
    example_values: List[Any] = Field(default_factory=list)
    min_value: Optional[Any] = None
    max_value: Optional[Any] = None
    mean_value: Optional[float] = None
    median_value: Optional[float] = None
    std_value: Optional[float] = None
    mixed_type_warning: Optional[str] = None


class DatasetMetadata(BaseModel):
    id: str
    name: str
    filename: str
    file_size_bytes: int
    delimiter: str
    encoding: str
    row_count: int
    column_count: int
    created_at: str
    updated_at: str
    has_pending_confirmations: bool = False
    operation_count: int = 0


class DatasetUploadResponse(BaseModel):
    dataset: DatasetMetadata
    columns: List[ColumnSchema]
    ambiguous_conversions: List[AmbiguousConversion] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class DatasetDetailResponse(BaseModel):
    dataset: DatasetMetadata
    columns: List[ColumnSchema]
    ambiguous_conversions: List[AmbiguousConversion] = Field(default_factory=list)


class ConfirmConversionsRequest(BaseModel):
    decisions: Dict[str, Literal["numeric", "datetime", "categorical", "text", "boolean", "keep"]]


class TypeOverrideRequest(BaseModel):
    column_id: str
    new_type: ColumnType


class DatasetOverview(BaseModel):
    dataset_id: str
    name: str
    row_count: int
    column_count: int
    total_missing_cells: int
    missing_cells_pct: float
    duplicate_rows: int
    numeric_columns: int
    categorical_columns: int
    date_columns: int
    boolean_columns: int
    text_columns: int
    memory_usage_bytes: int
    memory_usage_human: str
    numeric_summary: List[Dict[str, Any]] = Field(default_factory=list)
    categorical_summary: List[Dict[str, Any]] = Field(default_factory=list)


class DatasetPreviewResponse(BaseModel):
    columns: List[ColumnSchema]
    rows: List[Dict[str, Any]]
    total_rows: int
    page: int
    page_size: int
    total_pages: int
    mode: Literal["page", "head", "tail"] = "page"
