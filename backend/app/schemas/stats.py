from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DescriptiveStatColumn(BaseModel):
    column_id: str
    original_name: str
    count: int
    missing: int
    mean: Optional[float] = None
    median: Optional[float] = None
    mode: Optional[Any] = None
    min: Optional[float] = None
    max: Optional[float] = None
    range: Optional[float] = None
    variance: Optional[float] = None
    std: Optional[float] = None
    q25: Optional[float] = None
    q50: Optional[float] = None
    q75: Optional[float] = None
    iqr: Optional[float] = None
    skewness: Optional[float] = None
    kurtosis: Optional[float] = None
    note: Optional[str] = None


class CorrelationMatrix(BaseModel):
    method: str
    columns: List[str]
    labels: Dict[str, str]
    matrix: List[List[Optional[float]]]
    top_pairs: List[Dict[str, Any]] = Field(default_factory=list)
    causation_note: str


class CrosstabRequest(BaseModel):
    row_column_id: str
    col_column_id: str


class CrosstabResponse(BaseModel):
    row_label: str
    col_label: str
    row_values: List[str]
    col_values: List[str]
    counts: List[List[int]]
    row_totals: List[int]
    col_totals: List[int]
    grand_total: int


class RegressionRequest(BaseModel):
    x_column_id: str
    y_column_id: str


class RegressionResponse(BaseModel):
    x_label: str
    y_label: str
    n_observations: int
    slope: Optional[float] = None
    intercept: Optional[float] = None
    r_squared: Optional[float] = None
    p_value: Optional[float] = None
    std_err: Optional[float] = None
    interpretation: str
    warnings: List[str] = Field(default_factory=list)


class OutlierAnalysisColumn(BaseModel):
    column_id: str
    original_name: str
    iqr_outlier_count: int
    iqr_lower_bound: Optional[float] = None
    iqr_upper_bound: Optional[float] = None
    zscore_outlier_count: int
    zscore_applicable: bool
    zscore_note: str
    sample_outliers: List[float] = Field(default_factory=list)


class ConfidenceIntervalColumn(BaseModel):
    column_id: str
    original_name: str
    n: int
    mean: Optional[float] = None
    ci_95_low: Optional[float] = None
    ci_95_high: Optional[float] = None
    margin_of_error: Optional[float] = None
    assumptions: str
    applicable: bool


class StatisticsSummaryResponse(BaseModel):
    dataset_id: str
    descriptive: List[DescriptiveStatColumn]
    pearson_correlation: Optional[CorrelationMatrix] = None
    spearman_correlation: Optional[CorrelationMatrix] = None
    covariance: Optional[CorrelationMatrix] = None
    outliers: List[OutlierAnalysisColumn] = Field(default_factory=list)
    confidence_intervals: List[ConfidenceIntervalColumn] = Field(default_factory=list)
