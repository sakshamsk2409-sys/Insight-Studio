export type ColumnType = 'numeric' | 'categorical' | 'boolean' | 'datetime' | 'text'

export type NavSection =
  | 'overview'
  | 'explorer'
  | 'quality'
  | 'statistics'
  | 'visualizations'
  | 'query'
  | 'dashboards'
  | 'reports'

export interface AmbiguousConversion {
  column_id: string
  original_name: string
  detected_issue: string
  suggested_type: ColumnType
  parseable_ratio: number
  sample_problem_values: string[]
}

export interface ColumnSchema {
  original_name: string
  internal_id: string
  inferred_type: ColumnType
  effective_type: ColumnType
  pandas_dtype: string
  possible_identifier: boolean
  missing_count: number
  missing_pct: number
  unique_count: number
  example_values: unknown[]
  min_value: unknown
  max_value: unknown
  mean_value: number | null
  median_value: number | null
  std_value: number | null
  mixed_type_warning: string | null
}

export interface DatasetMetadata {
  id: string
  name: string
  filename: string
  file_size_bytes: number
  delimiter: string
  encoding: string
  row_count: number
  column_count: number
  created_at: string
  updated_at: string
  has_pending_confirmations: boolean
  operation_count: number
}

export interface DatasetUploadResponse {
  dataset: DatasetMetadata
  columns: ColumnSchema[]
  ambiguous_conversions: AmbiguousConversion[]
  warnings: string[]
}

export interface DatasetDetailResponse {
  dataset: DatasetMetadata
  columns: ColumnSchema[]
  ambiguous_conversions: AmbiguousConversion[]
}

export interface DatasetOverview {
  dataset_id: string
  name: string
  row_count: number
  column_count: number
  total_missing_cells: number
  missing_cells_pct: number
  duplicate_rows: number
  numeric_columns: number
  categorical_columns: number
  date_columns: number
  boolean_columns: number
  text_columns: number
  memory_usage_bytes: number
  memory_usage_human: string
  numeric_summary: Array<Record<string, unknown>>
  categorical_summary: Array<Record<string, unknown>>
}

export interface DatasetPreviewResponse {
  columns: ColumnSchema[]
  rows: Array<Record<string, unknown>>
  total_rows: number
  page: number
  page_size: number
  total_pages: number
  mode: 'page' | 'head' | 'tail'
}

export interface QualityColumnIssue {
  column_id: string
  original_name: string
  effective_type: string
  missing_count: number
  missing_pct: number
  unique_count: number
  is_constant: boolean
  is_high_cardinality: boolean
  outlier_count: number
  mixed_type_issue: string | null
  suspicious_date_count: number
  suspicious_date_examples: string[]
}

export interface QualityReport {
  dataset_id: string
  row_count: number
  column_count: number
  duplicate_rows: number
  total_missing_cells: number
  constant_columns: string[]
  high_cardinality_columns: string[]
  mixed_type_columns: string[]
  suspicious_date_columns: string[]
  columns: QualityColumnIssue[]
}

export type TransformOperationType =
  | 'remove_duplicates'
  | 'drop_missing_rows'
  | 'fill_numeric_mean'
  | 'fill_numeric_median'
  | 'fill_categorical_mode'
  | 'rename_column'
  | 'change_type'
  | 'remove_columns'
  | 'trim_whitespace'

export interface OperationHistoryEntry {
  step: number
  operation: TransformOperationType
  description: string
  columns: string[]
  params: Record<string, unknown>
  rows_before: number
  rows_after: number
  cols_before: number
  cols_after: number
  applied_at: string
}

export interface TransformResponse {
  preview_only: boolean
  summary: string
  rows_before: number
  rows_after: number
  cols_before: number
  cols_after: number
  affected_rows: number
  sample_rows: Array<Record<string, unknown>>
  history: OperationHistoryEntry[]
}

export type FilterOperator =
  | 'eq'
  | 'neq'
  | 'gt'
  | 'gte'
  | 'lt'
  | 'lte'
  | 'contains'
  | 'starts_with'
  | 'ends_with'
  | 'in_list'
  | 'between'
  | 'is_missing'
  | 'is_not_missing'

export type AggregationFunc = 'count' | 'sum' | 'avg' | 'median' | 'min' | 'max' | 'std' | 'nunique'

export interface FilterCondition {
  column_id: string
  operator: FilterOperator
  value?: unknown
  value_to?: unknown
}

export interface AggregationSpec {
  column_id: string
  func: AggregationFunc
  alias?: string
}

export interface SortSpec {
  column_id: string
  direction: 'asc' | 'desc'
}

export interface StructuredQueryRequest {
  dataset_id: string
  columns?: string[]
  filters?: FilterCondition[]
  filter_logic?: 'AND' | 'OR'
  group_by?: string[]
  aggregations?: AggregationSpec[]
  sort_by?: SortSpec[]
  limit?: number
}

export interface StructuredQueryResponse {
  summary_english: string
  columns: string[]
  column_labels: Record<string, string>
  rows: Array<Record<string, unknown>>
  matching_rows: number
  returned_rows: number
  execution_ms: number
  suggested_chart: {
    chart_type: string
    x_key: string
    y_key: string
    x_label: string
    y_label: string
  } | null
}

export interface NLDisambiguationOption {
  label: string
  column_id?: string | null
  operation?: string | null
}

export interface NLQueryParseResponse {
  understood: boolean
  ambiguous: boolean
  confidence: number
  explanation: string
  provider: string
  structured_query: StructuredQueryRequest | null
  clarification_prompt: string | null
  options: NLDisambiguationOption[]
  unsupported_reason: string | null
}

export type ChartType =
  | 'bar'
  | 'horizontal_bar'
  | 'line'
  | 'area'
  | 'scatter'
  | 'bubble'
  | 'histogram'
  | 'box'
  | 'violin'
  | 'heatmap'
  | 'treemap'
  | 'pie'
  | 'donut'
  | 'stacked_bar'

export type ChartAggregation = 'none' | 'count' | 'sum' | 'avg' | 'median' | 'min' | 'max'

export interface ChartConfig {
  chart_type: ChartType
  x_column?: string | null
  y_column?: string | null
  size_column?: string | null
  color_column?: string | null
  aggregation: ChartAggregation
  filters?: FilterCondition[]
  filter_logic?: 'AND' | 'OR'
  sort_order?: 'none' | 'asc' | 'desc'
  title?: string | null
  x_label?: string | null
  y_label?: string | null
  show_legend?: boolean
  max_categories?: number
  max_points?: number
}

export interface ChartRecommendation {
  id: string
  title: string
  chart_type: ChartType
  reason: string
  score: number
  config: ChartConfig
}

export interface ChartRenderResponse {
  data: Array<Record<string, unknown>>
  layout: Record<string, unknown>
  warnings: string[]
  total_rows_used: number
  sampled: boolean
}

export interface DashboardChartItem {
  id: string
  title: string
  config: ChartConfig
  width: 'half' | 'full'
}

export interface DashboardRecord {
  id: string
  name: string
  description: string
  dataset_id: string
  dataset_name?: string | null
  global_filters: FilterCondition[]
  charts: DashboardChartItem[]
  created_at: string
  updated_at: string
}

export interface DescriptiveStatColumn {
  column_id: string
  original_name: string
  count: number
  missing: number
  mean: number | null
  median: number | null
  mode: unknown
  min: number | null
  max: number | null
  range: number | null
  variance: number | null
  std: number | null
  q25: number | null
  q50: number | null
  q75: number | null
  iqr: number | null
  skewness: number | null
  kurtosis: number | null
  note: string | null
}

export interface CorrelationMatrix {
  method: string
  columns: string[]
  labels: Record<string, string>
  matrix: Array<Array<number | null>>
  top_pairs: Array<{
    col_a: string
    col_b: string
    label_a: string
    label_b: string
    value: number
    summary: string
  }>
  causation_note: string
}

export interface StatisticsSummaryResponse {
  dataset_id: string
  descriptive: DescriptiveStatColumn[]
  pearson_correlation: CorrelationMatrix | null
  spearman_correlation: CorrelationMatrix | null
  covariance: CorrelationMatrix | null
  outliers: Array<{
    column_id: string
    original_name: string
    iqr_outlier_count: number
    iqr_lower_bound: number | null
    iqr_upper_bound: number | null
    zscore_outlier_count: number
    zscore_applicable: boolean
    zscore_note: string
    sample_outliers: number[]
  }>
  confidence_intervals: Array<{
    column_id: string
    original_name: string
    n: number
    mean: number | null
    ci_95_low: number | null
    ci_95_high: number | null
    margin_of_error: number | null
    assumptions: string
    applicable: boolean
  }>
}

export interface CrosstabResponse {
  row_label: string
  col_label: string
  row_values: string[]
  col_values: string[]
  counts: number[][]
  row_totals: number[]
  col_totals: number[]
  grand_total: number
}

export interface RegressionResponse {
  x_label: string
  y_label: string
  n_observations: number
  slope: number | null
  intercept: number | null
  r_squared: number | null
  p_value: number | null
  std_err: number | null
  interpretation: string
  warnings: string[]
}
