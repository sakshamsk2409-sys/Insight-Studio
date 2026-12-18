from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

TransformOperationType = Literal[
    "remove_duplicates",
    "drop_missing_rows",
    "fill_numeric_mean",
    "fill_numeric_median",
    "fill_categorical_mode",
    "rename_column",
    "change_type",
    "remove_columns",
    "trim_whitespace",
]


class QualityColumnIssue(BaseModel):
    column_id: str
    original_name: str
    effective_type: str
    missing_count: int
    missing_pct: float
    unique_count: int
    is_constant: bool = False
    is_high_cardinality: bool = False
    outlier_count: int = 0
    mixed_type_issue: Optional[str] = None
    suspicious_date_count: int = 0
    suspicious_date_examples: List[str] = Field(default_factory=list)


class QualityReport(BaseModel):
    dataset_id: str
    row_count: int
    column_count: int
    duplicate_rows: int
    total_missing_cells: int
    constant_columns: List[str] = Field(default_factory=list)
    high_cardinality_columns: List[str] = Field(default_factory=list)
    mixed_type_columns: List[str] = Field(default_factory=list)
    suspicious_date_columns: List[str] = Field(default_factory=list)
    columns: List[QualityColumnIssue] = Field(default_factory=list)


class TransformRequest(BaseModel):
    operation: TransformOperationType
    columns: List[str] = Field(default_factory=list)
    params: Dict[str, Any] = Field(default_factory=dict)
    preview_only: bool = False


class OperationHistoryEntry(BaseModel):
    step: int
    operation: TransformOperationType
    description: str
    columns: List[str] = Field(default_factory=list)
    params: Dict[str, Any] = Field(default_factory=dict)
    rows_before: int
    rows_after: int
    cols_before: int
    cols_after: int
    applied_at: str


class TransformResponse(BaseModel):
    preview_only: bool
    summary: str
    rows_before: int
    rows_after: int
    cols_before: int
    cols_after: int
    affected_rows: int
    sample_rows: List[Dict[str, Any]] = Field(default_factory=list)
    history: List[OperationHistoryEntry] = Field(default_factory=list)
