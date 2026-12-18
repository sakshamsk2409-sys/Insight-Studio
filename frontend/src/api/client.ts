import type {
  ChartConfig,
  ChartRecommendation,
  ChartRenderResponse,
  ColumnType,
  CrosstabResponse,
  DashboardChartItem,
  DashboardRecord,
  DatasetDetailResponse,
  DatasetMetadata,
  DatasetOverview,
  DatasetPreviewResponse,
  DatasetUploadResponse,
  FilterCondition,
  NLQueryParseResponse,
  OperationHistoryEntry,
  QualityReport,
  RegressionResponse,
  StatisticsSummaryResponse,
  StructuredQueryRequest,
  StructuredQueryResponse,
  TransformOperationType,
  TransformResponse,
} from '../types'

const BASE = ''

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${url}`, init)
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`
    try {
      const err = await resp.json()
      if (err?.detail) msg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail)
    } catch {
      // keep fallback message
    }
    throw new Error(msg)
  }
  return resp.json() as Promise<T>
}

export function uploadDatasetWithProgress(
  file: File,
  onProgress: (pct: number) => void,
): Promise<DatasetUploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', '/api/datasets/upload')
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) {
        onProgress(Math.round((e.loaded / e.total) * 100))
      }
    }
    xhr.onload = () => {
      try {
        const data = JSON.parse(xhr.responseText)
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(data as DatasetUploadResponse)
        } else {
          reject(new Error(data?.detail || `Upload failed (${xhr.status})`))
        }
      } catch {
        reject(new Error(`Upload failed (${xhr.status})`))
      }
    }
    xhr.onerror = () => reject(new Error('Network error while uploading CSV file.'))
    const form = new FormData()
    form.append('file', file)
    xhr.send(form)
  })
}

export const api = {
  listSamples: () => request<string[]>('/api/datasets/samples'),
  loadSample: (name: string) =>
    request<DatasetUploadResponse>(`/api/datasets/load-sample/${encodeURIComponent(name)}`, {
      method: 'POST',
    }),
  listDatasets: () => request<DatasetMetadata[]>('/api/datasets'),
  getDataset: (id: string) => request<DatasetDetailResponse>(`/api/datasets/${id}`),
  deleteDataset: (id: string) =>
    request<{ deleted: boolean }>(`/api/datasets/${id}`, { method: 'DELETE' }),
  confirmConversions: (
    id: string,
    decisions: Record<string, 'numeric' | 'datetime' | 'categorical' | 'text' | 'boolean' | 'keep'>,
  ) =>
    request<DatasetDetailResponse>(`/api/datasets/${id}/confirm-conversions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decisions }),
    }),
  overrideType: (id: string, columnId: string, newType: ColumnType) =>
    request<DatasetDetailResponse>(`/api/datasets/${id}/override-type`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ column_id: columnId, new_type: newType }),
    }),
  getOverview: (id: string) => request<DatasetOverview>(`/api/datasets/${id}/overview`),
  getPreview: (
    id: string,
    params: {
      page?: number
      pageSize?: number
      mode?: 'page' | 'head' | 'tail'
      search?: string
      sortBy?: string
      sortDir?: 'asc' | 'desc'
    },
  ) => {
    const qs = new URLSearchParams()
    if (params.page) qs.set('page', String(params.page))
    if (params.pageSize) qs.set('page_size', String(params.pageSize))
    if (params.mode) qs.set('mode', params.mode)
    if (params.search) qs.set('search', params.search)
    if (params.sortBy) qs.set('sort_by', params.sortBy)
    if (params.sortDir) qs.set('sort_dir', params.sortDir)
    return request<DatasetPreviewResponse>(`/api/datasets/${id}/preview?${qs.toString()}`)
  },

  // Quality & Transforms
  getQuality: (id: string) => request<QualityReport>(`/api/datasets/${id}/quality`),
  getHistory: (id: string) => request<OperationHistoryEntry[]>(`/api/datasets/${id}/history`),
  transform: (
    id: string,
    body: {
      operation: TransformOperationType
      columns?: string[]
      params?: Record<string, unknown>
      preview_only?: boolean
    },
  ) =>
    request<TransformResponse>(`/api/datasets/${id}/transform`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  undoTransform: (id: string) =>
    request<OperationHistoryEntry[]>(`/api/datasets/${id}/undo`, { method: 'POST' }),
  resetDataset: (id: string) =>
    request<OperationHistoryEntry[]>(`/api/datasets/${id}/reset`, { method: 'POST' }),

  // Statistics
  getStatistics: (id: string) => request<StatisticsSummaryResponse>(`/api/datasets/${id}/statistics`),
  runCrosstab: (id: string, rowColId: string, colColId: string) =>
    request<CrosstabResponse>(`/api/datasets/${id}/statistics/crosstab`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ row_column_id: rowColId, col_column_id: colColId }),
    }),
  runRegression: (id: string, xColId: string, yColId: string) =>
    request<RegressionResponse>(`/api/datasets/${id}/statistics/regression`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ x_column_id: xColId, y_column_id: yColId }),
    }),

  // Query & NL
  runQuery: (body: StructuredQueryRequest) =>
    request<StructuredQueryResponse>('/api/query/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  parseNL: (datasetId: string, prompt: string) =>
    request<NLQueryParseResponse>('/api/query/parse-nl', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dataset_id: datasetId, prompt }),
    }),

  // Charts
  getChartRecommendations: (id: string) =>
    request<{ dataset_id: string; recommendations: ChartRecommendation[] }>(
      `/api/datasets/${id}/charts/recommendations`,
    ),
  renderChart: (datasetId: string, config: ChartConfig) =>
    request<ChartRenderResponse>('/api/charts/render', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dataset_id: datasetId, config }),
    }),

  // Dashboards
  listDashboards: (datasetId?: string) =>
    request<DashboardRecord[]>(
      datasetId ? `/api/dashboards?dataset_id=${encodeURIComponent(datasetId)}` : '/api/dashboards',
    ),
  createDashboard: (body: {
    name: string
    description: string
    dataset_id: string
    global_filters: FilterCondition[]
    charts: DashboardChartItem[]
  }) =>
    request<DashboardRecord>('/api/dashboards', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  updateDashboard: (
    id: string,
    body: {
      name?: string
      description?: string
      global_filters?: FilterCondition[]
      charts?: DashboardChartItem[]
    },
  ) =>
    request<DashboardRecord>(`/api/dashboards/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  deleteDashboard: (id: string) =>
    request<{ deleted: boolean }>(`/api/dashboards/${id}`, { method: 'DELETE' }),

  // Exports (download blobs)
  async downloadExport(
    datasetId: string,
    format: 'csv' | 'json' | 'html' | 'pdf',
    body: { filters?: FilterCondition[]; filter_logic?: 'AND' | 'OR'; selected_charts?: Array<Record<string, unknown>> },
    fallbackFilename: string,
  ) {
    const resp = await fetch(`/api/datasets/${datasetId}/export/${format}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    if (!resp.ok) {
      let msg = `Export failed (${resp.status})`
      try {
        const err = await resp.json()
        if (err?.detail) msg = err.detail
      } catch {
        // ignore
      }
      throw new Error(msg)
    }
    const blob = await resp.blob()
    const disp = resp.headers.get('Content-Disposition') || ''
    const match = disp.match(/filename="([^"]+)"/)
    const filename = match ? match[1] : fallbackFilename
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },
}
