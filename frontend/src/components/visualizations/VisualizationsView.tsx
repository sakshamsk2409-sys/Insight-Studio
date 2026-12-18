import { useEffect, useState } from 'react'
import { BookmarkPlus, Plus, Sparkles, Trash2 } from 'lucide-react'
import { api } from '../../api/client'
import type {
  ChartAggregation,
  ChartConfig,
  ChartRecommendation,
  ChartRenderResponse,
  ChartType,
  ColumnSchema,
  DashboardRecord,
  FilterCondition,
  FilterOperator,
} from '../../types'
import { PlotlyChart } from '../ui/PlotlyChart'
import {
  Badge,
  Button,
  Card,
  CardHeader,
  ErrorBanner,
  LoadingState,
  Modal,
  inputClass,
  selectClass,
} from '../ui/Primitives'

const CHART_TYPES: Array<{ id: ChartType; label: string }> = [
  { id: 'bar', label: 'Bar Chart' },
  { id: 'horizontal_bar', label: 'Horizontal Bar' },
  { id: 'stacked_bar', label: 'Stacked Bar' },
  { id: 'line', label: 'Line Chart' },
  { id: 'area', label: 'Area Chart' },
  { id: 'scatter', label: 'Scatter Plot' },
  { id: 'bubble', label: 'Bubble Chart' },
  { id: 'histogram', label: 'Histogram' },
  { id: 'box', label: 'Box Plot' },
  { id: 'violin', label: 'Violin Plot' },
  { id: 'heatmap', label: 'Heatmap' },
  { id: 'treemap', label: 'Treemap' },
  { id: 'donut', label: 'Donut Chart' },
  { id: 'pie', label: 'Pie Chart' },
]

export function VisualizationsView({
  datasetId,
  columns,
  refreshKey,
  dashboards,
  onDashboardSaved,
}: {
  datasetId: string
  columns: ColumnSchema[]
  refreshKey: string
  dashboards: DashboardRecord[]
  onDashboardSaved: () => void
}) {
  const [recommendations, setRecommendations] = useState<ChartRecommendation[]>([])
  const [loadingRecs, setLoadingRecs] = useState(true)
  const [config, setConfig] = useState<ChartConfig>({
    chart_type: 'bar',
    aggregation: 'sum',
    sort_order: 'desc',
    show_legend: true,
    filters: [],
    filter_logic: 'AND',
  })
  const [renderResult, setRenderResult] = useState<ChartRenderResponse | null>(null)
  const [rendering, setRendering] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Save to dashboard modal
  const [saveOpen, setSaveOpen] = useState(false)
  const [targetDashId, setTargetDashId] = useState<string>('new')
  const [newDashName, setNewDashName] = useState('')
  const [chartTitleInput, setChartTitleInput] = useState('')
  const [savedNotice, setSavedNotice] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoadingRecs(true)
    setError(null)
    api
      .getChartRecommendations(datasetId)
      .then((res) => {
        if (cancelled) return
        setRecommendations(res.recommendations)
        if (res.recommendations.length > 0) {
          setConfig({ ...res.recommendations[0].config, show_legend: true, filters: [] })
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load recommendations.')
      })
      .finally(() => {
        if (!cancelled) setLoadingRecs(false)
      })
    return () => {
      cancelled = true
    }
  }, [datasetId, refreshKey])

  useEffect(() => {
    if (!config.x_column && config.chart_type !== 'heatmap') return
    let cancelled = false
    setRendering(true)
    setError(null)
    api
      .renderChart(datasetId, config)
      .then((res) => {
        if (!cancelled) setRenderResult(res)
      })
      .catch((err) => {
        if (!cancelled) {
          setRenderResult(null)
          setError(err instanceof Error ? err.message : 'Could not render chart with these columns.')
        }
      })
      .finally(() => {
        if (!cancelled) setRendering(false)
      })
    return () => {
      cancelled = true
    }
  }, [datasetId, refreshKey, config])

  const numCols = columns.filter((c) => c.effective_type === 'numeric')

  const addFilter = () => {
    if (!columns[0]) return
    const next: FilterCondition = {
      column_id: columns[0].internal_id,
      operator: 'eq',
      value: '',
    }
    setConfig((c) => ({ ...c, filters: [...(c.filters || []), next] }))
  }

  const handleAddToDashboard = async () => {
    setError(null)
    const itemId = `chart-${Date.now()}`
    const title = chartTitleInput.trim() || config.title || `${config.chart_type} chart`
    const chartItem = {
      id: itemId,
      title,
      width: 'half' as const,
      config: { ...config, title },
    }
    try {
      if (targetDashId === 'new') {
        await api.createDashboard({
          name: newDashName.trim() || 'Analytics Dashboard',
          description: 'Created from Visualizations Studio',
          dataset_id: datasetId,
          global_filters: [],
          charts: [chartItem],
        })
      } else {
        const existing = dashboards.find((d) => d.id === targetDashId)
        if (!existing) throw new Error('Selected dashboard not found.')
        await api.updateDashboard(existing.id, {
          charts: [...existing.charts, chartItem],
        })
      }
      setSaveOpen(false)
      setSavedNotice(`Added "${title}" to dashboard.`)
      onDashboardSaved()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save chart to dashboard.')
    }
  }

  const compatibleDashboards = dashboards.filter((d) => d.dataset_id === datasetId)

  return (
    <div className="space-y-6">
      {/* Smart Recommendations Strip */}
      <Card>
        <CardHeader
          title="Smart Chart Recommendations"
          subtitle="Automatically suggested from your dataset's column types, cardinality, and distributions"
        />
        <div className="p-4">
          {loadingRecs ? (
            <LoadingState message="Analyzing columns for best charts..." />
          ) : recommendations.length === 0 ? (
            <p className="text-xs text-[#A1A1AA]">
              No automatic chart recommendations were generated for this schema. Use the chart studio below to build one manually.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
              {recommendations.map((rec) => {
                const selected =
                  config.chart_type === rec.config.chart_type &&
                  config.x_column === rec.config.x_column &&
                  config.y_column === rec.config.y_column
                return (
                  <button
                    key={rec.id}
                    onClick={() => setConfig({ ...rec.config, show_legend: true, filters: [] })}
                    className={`rounded-xl border p-4 text-left transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#854DFF] ${
                      selected
                        ? 'border-[#854DFF] bg-[#854DFF]/15 shadow-glow-sm'
                        : 'border-[#303036] bg-[#1C1C20]/70 hover:border-[#854DFF]/50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-white">{rec.title}</span>
                      <Badge tone="purple">{rec.chart_type.replace('_', ' ')}</Badge>
                    </div>
                    <p className="mt-1.5 text-xs text-[#A1A1AA]">{rec.reason}</p>
                  </button>
                )
              })}
            </div>
          )}
        </div>
      </Card>

      {savedNotice && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-950/30 px-4 py-2.5 text-xs text-emerald-200">
          {savedNotice}
        </div>
      )}
      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {/* Interactive Chart Studio */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-4">
        <Card className="p-5 xl:col-span-1">
          <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-white">
            <Sparkles className="h-4 w-4 text-[#B99CFF]" />
            <span>Chart Options</span>
          </div>

          <div className="space-y-3.5 text-xs">
            <div>
              <label className="mb-1 block text-[#A1A1AA]">Chart Type</label>
              <select
                aria-label="Chart Type"
                className={`${selectClass} w-full text-xs`}
                value={config.chart_type}
                onChange={(e) => setConfig((c) => ({ ...c, chart_type: e.target.value as ChartType }))}
              >
                {CHART_TYPES.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.label}
                  </option>
                ))}
              </select>
            </div>

            {config.chart_type !== 'heatmap' && (
              <div>
                <label className="mb-1 block text-[#A1A1AA]">X Column</label>
                <select
                  aria-label="X Column"
                  className={`${selectClass} w-full text-xs`}
                  value={config.x_column || ''}
                  onChange={(e) => setConfig((c) => ({ ...c, x_column: e.target.value || null }))}
                >
                  <option value="">Select column...</option>
                  {columns.map((col) => (
                    <option key={col.internal_id} value={col.internal_id}>
                      {col.original_name} ({col.effective_type})
                    </option>
                  ))}
                </select>
              </div>
            )}

            {config.chart_type !== 'histogram' && config.chart_type !== 'heatmap' && (
              <div>
                <label className="mb-1 block text-[#A1A1AA]">Y Column (Numeric for metrics)</label>
                <select
                  aria-label="Y Column"
                  className={`${selectClass} w-full text-xs`}
                  value={config.y_column || ''}
                  onChange={(e) => setConfig((c) => ({ ...c, y_column: e.target.value || null }))}
                >
                  <option value="">None (Record Count)</option>
                  {numCols.map((col) => (
                    <option key={col.internal_id} value={col.internal_id}>
                      {col.original_name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {config.chart_type === 'bubble' && (
              <div>
                <label className="mb-1 block text-[#A1A1AA]">Bubble Size Column</label>
                <select
                  className={`${selectClass} w-full text-xs`}
                  value={config.size_column || ''}
                  onChange={(e) => setConfig((c) => ({ ...c, size_column: e.target.value || null }))}
                >
                  <option value="">Fixed size</option>
                  {numCols.map((col) => (
                    <option key={col.internal_id} value={col.internal_id}>
                      {col.original_name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div>
              <label className="mb-1 block text-[#A1A1AA]">Aggregation</label>
              <select
                aria-label="Chart Aggregation"
                className={`${selectClass} w-full text-xs`}
                value={config.aggregation}
                onChange={(e) => setConfig((c) => ({ ...c, aggregation: e.target.value as ChartAggregation }))}
              >
                <option value="none">None (Raw points)</option>
                <option value="count">Count</option>
                <option value="sum">Sum</option>
                <option value="avg">Average</option>
                <option value="median">Median</option>
                <option value="min">Minimum</option>
                <option value="max">Maximum</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-[#A1A1AA]">Color Grouping (optional)</label>
              <select
                className={`${selectClass} w-full text-xs`}
                value={config.color_column || ''}
                onChange={(e) => setConfig((c) => ({ ...c, color_column: e.target.value || null }))}
              >
                <option value="">None</option>
                {columns
                  .filter((c) => c.effective_type === 'categorical' || c.effective_type === 'boolean')
                  .map((col) => (
                    <option key={col.internal_id} value={col.internal_id}>
                      {col.original_name}
                    </option>
                  ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-[#A1A1AA]">Sort Order</label>
                <select
                  className={`${selectClass} w-full text-xs`}
                  value={config.sort_order || 'none'}
                  onChange={(e) =>
                    setConfig((c) => ({ ...c, sort_order: e.target.value as 'none' | 'asc' | 'desc' }))
                  }
                >
                  <option value="none">Default</option>
                  <option value="desc">Highest First</option>
                  <option value="asc">Lowest First</option>
                </select>
              </div>
              <div className="flex items-end pb-1.5">
                <label className="flex items-center gap-2 text-xs text-white">
                  <input
                    type="checkbox"
                    checked={config.show_legend ?? true}
                    onChange={(e) => setConfig((c) => ({ ...c, show_legend: e.target.checked }))}
                    className="accent-[#854DFF]"
                  />
                  Show Legend
                </label>
              </div>
            </div>

            <div>
              <label className="mb-1 block text-[#A1A1AA]">Chart Title</label>
              <input
                type="text"
                placeholder="Auto title"
                value={config.title || ''}
                onChange={(e) => setConfig((c) => ({ ...c, title: e.target.value }))}
                className={`${inputClass} w-full text-xs`}
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-[#A1A1AA]">X Axis Label</label>
                <input
                  type="text"
                  placeholder="Auto"
                  value={config.x_label || ''}
                  onChange={(e) => setConfig((c) => ({ ...c, x_label: e.target.value }))}
                  className={`${inputClass} w-full text-xs`}
                />
              </div>
              <div>
                <label className="mb-1 block text-[#A1A1AA]">Y Axis Label</label>
                <input
                  type="text"
                  placeholder="Auto"
                  value={config.y_label || ''}
                  onChange={(e) => setConfig((c) => ({ ...c, y_label: e.target.value }))}
                  className={`${inputClass} w-full text-xs`}
                />
              </div>
            </div>

            {/* Inline Chart Filters */}
            <div className="border-t border-[#303036] pt-3">
              <div className="mb-2 flex items-center justify-between">
                <span className="font-medium text-[#A1A1AA]">Chart Filters</span>
                <button
                  onClick={addFilter}
                  className="inline-flex items-center gap-1 text-[#B99CFF] hover:text-white"
                >
                  <Plus className="h-3.5 w-3.5" /> Add
                </button>
              </div>
              <div className="space-y-2">
                {(config.filters || []).map((f, idx) => (
                  <div key={idx} className="space-y-1.5 rounded-lg border border-[#303036] bg-[#1C1C20] p-2">
                    <div className="flex items-center gap-1">
                      <select
                        className={`${selectClass} flex-1 py-1 text-[11px]`}
                        value={f.column_id}
                        onChange={(e) => {
                          const next = [...(config.filters || [])]
                          next[idx] = { ...f, column_id: e.target.value }
                          setConfig((c) => ({ ...c, filters: next }))
                        }}
                      >
                        {columns.map((c) => (
                          <option key={c.internal_id} value={c.internal_id}>
                            {c.original_name}
                          </option>
                        ))}
                      </select>
                      <button
                        aria-label="Remove filter"
                        onClick={() =>
                          setConfig((c) => ({
                            ...c,
                            filters: (c.filters || []).filter((_, i) => i !== idx),
                          }))
                        }
                        className="p-1 text-[#A1A1AA] hover:text-red-300"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                    <div className="flex gap-1">
                      <select
                        className={`${selectClass} w-24 py-1 text-[11px]`}
                        value={f.operator}
                        onChange={(e) => {
                          const next = [...(config.filters || [])]
                          next[idx] = { ...f, operator: e.target.value as FilterOperator }
                          setConfig((c) => ({ ...c, filters: next }))
                        }}
                      >
                        <option value="eq">Equals</option>
                        <option value="neq">Not eq</option>
                        <option value="gt">&gt;</option>
                        <option value="lt">&lt;</option>
                        <option value="contains">Contains</option>
                        <option value="is_not_missing">Not null</option>
                      </select>
                      {f.operator !== 'is_missing' && f.operator !== 'is_not_missing' && (
                        <input
                          type="text"
                          placeholder="Value"
                          value={String(f.value ?? '')}
                          onChange={(e) => {
                            const next = [...(config.filters || [])]
                            next[idx] = { ...f, value: e.target.value }
                            setConfig((c) => ({ ...c, filters: next }))
                          }}
                          className={`${inputClass} min-w-0 flex-1 py-1 text-[11px]`}
                        />
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Card>

        <Card className="xl:col-span-3">
          <CardHeader
            title="Interactive Visualization"
            subtitle={
              renderResult
                ? `Using ${renderResult.total_rows_used.toLocaleString()} row(s)${renderResult.sampled ? ' (sampled for speed)' : ''}`
                : 'Select columns to render chart'
            }
            action={
              <Button
                size="sm"
                variant="primary"
                disabled={!renderResult}
                onClick={() => {
                  setChartTitleInput(config.title || `${config.chart_type} chart`)
                  setTargetDashId(compatibleDashboards[0]?.id || 'new')
                  setSaveOpen(true)
                }}
              >
                <BookmarkPlus className="h-3.5 w-3.5" />
                Save to Dashboard
              </Button>
            }
          />
          <div className="p-5">
            {rendering && !renderResult ? (
              <LoadingState message="Rendering interactive Plotly chart..." />
            ) : renderResult ? (
              <div className="space-y-3">
                {renderResult.warnings.length > 0 && (
                  <div className="rounded-lg border border-amber-500/35 bg-amber-950/20 px-3 py-2 text-xs text-amber-200">
                    {renderResult.warnings.join(' ')}
                  </div>
                )}
                <PlotlyChart
                  data={renderResult.data}
                  layout={renderResult.layout}
                  height={440}
                  exportName={(config.title || config.chart_type).replace(/\s+/g, '_').toLowerCase()}
                />
              </div>
            ) : (
              <p className="py-20 text-center text-xs text-[#A1A1AA]">
                Choose a recommendation above or pick X/Y columns on the left.
              </p>
            )}
          </div>
        </Card>
      </div>

      <Modal
        open={saveOpen}
        onClose={() => setSaveOpen(false)}
        title="Save Chart to Dashboard"
        subtitle="Persist this chart configuration and its filters to SQLite."
        maxWidth="max-w-md"
      >
        <div className="space-y-4 text-sm">
          <div>
            <label className="mb-1 block text-xs text-[#A1A1AA]">Chart Name</label>
            <input
              type="text"
              value={chartTitleInput}
              onChange={(e) => setChartTitleInput(e.target.value)}
              className={`${inputClass} w-full`}
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-[#A1A1AA]">Destination Dashboard</label>
            <select
              value={targetDashId}
              onChange={(e) => setTargetDashId(e.target.value)}
              className={`${selectClass} w-full`}
            >
              <option value="new">+ Create New Dashboard</option>
              {compatibleDashboards.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.charts.length} charts)
                </option>
              ))}
            </select>
          </div>
          {targetDashId === 'new' && (
            <div>
              <label className="mb-1 block text-xs text-[#A1A1AA]">New Dashboard Name</label>
              <input
                type="text"
                placeholder="e.g. Executive Overview"
                value={newDashName}
                onChange={(e) => setNewDashName(e.target.value)}
                className={`${inputClass} w-full`}
              />
            </div>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setSaveOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" onClick={() => void handleAddToDashboard()}>
              Save Chart
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
