import { useEffect, useState } from 'react'
import { LayoutDashboard, Plus, Save, Trash2 } from 'lucide-react'
import { api } from '../../api/client'
import type {
  ChartRenderResponse,
  ColumnSchema,
  DashboardChartItem,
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
  EmptyState,
  ErrorBanner,
  inputClass,
  selectClass,
} from '../ui/Primitives'

function DashboardChartCard({
  datasetId,
  item,
  globalFilters,
  onRename,
  onToggleWidth,
  onRemove,
}: {
  datasetId: string
  item: DashboardChartItem
  globalFilters: FilterCondition[]
  onRename: (newTitle: string) => void
  onToggleWidth: () => void
  onRemove: () => void
}) {
  const [rendered, setRendered] = useState<ChartRenderResponse | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [editingTitle, setEditingTitle] = useState(false)
  const [draftTitle, setDraftTitle] = useState(item.title)

  useEffect(() => {
    let cancelled = false
    setErr(null)
    const mergedFilters = [...(item.config.filters || []), ...globalFilters]
    api
      .renderChart(datasetId, {
        ...item.config,
        title: item.title,
        filters: mergedFilters,
      })
      .then((res) => {
        if (!cancelled) setRendered(res)
      })
      .catch((e) => {
        if (!cancelled) setErr(e instanceof Error ? e.message : 'Failed to render chart.')
      })
    return () => {
      cancelled = true
    }
  }, [datasetId, item, globalFilters])

  return (
    <Card className={item.width === 'full' ? 'lg:col-span-2' : ''}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#303036] px-4 py-3">
        {editingTitle ? (
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={draftTitle}
              onChange={(e) => setDraftTitle(e.target.value)}
              className={`${inputClass} py-1 text-xs`}
            />
            <Button
              size="sm"
              variant="primary"
              onClick={() => {
                onRename(draftTitle.trim() || item.title)
                setEditingTitle(false)
              }}
            >
              OK
            </Button>
          </div>
        ) : (
          <button
            onClick={() => {
              setDraftTitle(item.title)
              setEditingTitle(true)
            }}
            title="Click to rename chart"
            className="text-left text-sm font-semibold text-white hover:text-[#B99CFF]"
          >
            {item.title}
          </button>
        )}

        <div className="flex items-center gap-1.5">
          <Button size="sm" variant="ghost" onClick={onToggleWidth}>
            {item.width === 'full' ? 'Half Width' : 'Full Width'}
          </Button>
          <button
            onClick={onRemove}
            aria-label="Remove chart from dashboard"
            className="rounded p-1.5 text-[#A1A1AA] hover:bg-[#1C1C20] hover:text-red-300"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
      <div className="p-4">
        {err ? (
          <ErrorBanner message={err} />
        ) : rendered ? (
          <PlotlyChart
            data={rendered.data}
            layout={rendered.layout}
            height={320}
            exportName={item.title.replace(/\s+/g, '_').toLowerCase()}
          />
        ) : (
          <p className="py-12 text-center text-xs text-[#A1A1AA]">Rendering chart...</p>
        )}
      </div>
    </Card>
  )
}

export function DashboardsView({
  dashboards,
  activeDatasetId,
  columns,
  onDashboardsChanged,
  onSelectDataset,
}: {
  dashboards: DashboardRecord[]
  activeDatasetId: string
  columns: ColumnSchema[]
  onDashboardsChanged: () => void
  onSelectDataset: (id: string) => void
}) {
  const [selectedId, setSelectedId] = useState<string>(dashboards[0]?.id || '')
  const [newName, setNewName] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [savedToast, setSavedToast] = useState<string | null>(null)

  useEffect(() => {
    if (dashboards.length > 0 && !dashboards.some((d) => d.id === selectedId)) {
      setSelectedId(dashboards[0].id)
    }
  }, [dashboards, selectedId])

  const activeDash = dashboards.find((d) => d.id === selectedId) || null
  const [draftFilters, setDraftFilters] = useState<FilterCondition[]>([])
  const [draftCharts, setDraftCharts] = useState<DashboardChartItem[]>([])

  useEffect(() => {
    if (activeDash) {
      setDraftFilters(activeDash.global_filters || [])
      setDraftCharts(activeDash.charts || [])
      if (activeDash.dataset_id && activeDash.dataset_id !== activeDatasetId) {
        onSelectDataset(activeDash.dataset_id)
      }
    }
  }, [activeDash?.id])

  const createEmptyDashboard = async () => {
    if (!newName.trim()) return
    setError(null)
    try {
      const created = await api.createDashboard({
        name: newName.trim(),
        description: 'Custom analytics dashboard',
        dataset_id: activeDatasetId,
        global_filters: [],
        charts: [],
      })
      setNewName('')
      setSelectedId(created.id)
      onDashboardsChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create dashboard.')
    }
  }

  const saveDashboardChanges = async () => {
    if (!activeDash) return
    setError(null)
    try {
      await api.updateDashboard(activeDash.id, {
        global_filters: draftFilters,
        charts: draftCharts,
      })
      setSavedToast('Dashboard saved to SQLite.')
      setTimeout(() => setSavedToast(null), 2500)
      onDashboardsChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save dashboard.')
    }
  }

  const deleteDashboard = async (id: string) => {
    setError(null)
    try {
      await api.deleteDashboard(id)
      onDashboardsChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete dashboard.')
    }
  }

  return (
    <div className="space-y-6">
      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}
      {savedToast && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-950/30 px-4 py-2.5 text-xs text-emerald-200">
          {savedToast}
        </div>
      )}

      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Select saved dashboard"
              value={selectedId}
              onChange={(e) => setSelectedId(e.target.value)}
              className={`${selectClass} min-w-[220px] text-xs`}
            >
              {dashboards.length === 0 && <option value="">No saved dashboards</option>}
              {dashboards.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.dataset_name || d.dataset_id.slice(0, 8)} • {d.charts.length} charts)
                </option>
              ))}
            </select>
            {activeDash && (
              <>
                <Button size="sm" variant="primary" onClick={() => void saveDashboardChanges()}>
                  <Save className="h-3.5 w-3.5" />
                  Save Changes
                </Button>
                <Button size="sm" variant="danger" onClick={() => void deleteDashboard(activeDash.id)}>
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete
                </Button>
              </>
            )}
          </div>

          <div className="flex items-center gap-2">
            <input
              type="text"
              placeholder="New dashboard name..."
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className={`${inputClass} w-48 py-1.5 text-xs`}
            />
            <Button size="sm" variant="secondary" onClick={() => void createEmptyDashboard()}>
              <Plus className="h-3.5 w-3.5" />
              Create Dashboard
            </Button>
          </div>
        </div>
      </Card>

      {!activeDash ? (
        <EmptyState
          icon={<LayoutDashboard className="h-5 w-5" />}
          title="No Saved Dashboards Yet"
          description="Create a dashboard above or save charts directly from the Visualizations studio."
        />
      ) : (
        <>
          <Card>
            <CardHeader
              title={`Global Filters — ${activeDash.name}`}
              subtitle={`Dataset: ${activeDash.dataset_name || activeDash.dataset_id} • Applied across all charts in this dashboard`}
              action={
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() =>
                    columns[0] &&
                    setDraftFilters((prev) => [
                      ...prev,
                      { column_id: columns[0].internal_id, operator: 'eq', value: '' },
                    ])
                  }
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Global Filter
                </Button>
              }
            />
            <div className="space-y-2 p-4 text-xs">
              {draftFilters.length === 0 ? (
                <p className="text-[#A1A1AA]">No global filters applied.</p>
              ) : (
                draftFilters.map((f, idx) => (
                  <div key={idx} className="flex flex-wrap items-center gap-2">
                    <select
                      className={`${selectClass} text-xs`}
                      value={f.column_id}
                      onChange={(e) => {
                        const next = [...draftFilters]
                        next[idx] = { ...f, column_id: e.target.value }
                        setDraftFilters(next)
                      }}
                    >
                      {columns.map((c) => (
                        <option key={c.internal_id} value={c.internal_id}>
                          {c.original_name}
                        </option>
                      ))}
                    </select>
                    <select
                      className={`${selectClass} text-xs`}
                      value={f.operator}
                      onChange={(e) => {
                        const next = [...draftFilters]
                        next[idx] = { ...f, operator: e.target.value as FilterOperator }
                        setDraftFilters(next)
                      }}
                    >
                      <option value="eq">Equals</option>
                      <option value="neq">Not equals</option>
                      <option value="gt">Greater than</option>
                      <option value="lt">Less than</option>
                      <option value="contains">Contains</option>
                      <option value="is_not_missing">Is not missing</option>
                    </select>
                    {f.operator !== 'is_missing' && f.operator !== 'is_not_missing' && (
                      <input
                        type="text"
                        value={String(f.value ?? '')}
                        onChange={(e) => {
                          const next = [...draftFilters]
                          next[idx] = { ...f, value: e.target.value }
                          setDraftFilters(next)
                        }}
                        placeholder="Value"
                        className={`${inputClass} w-44 text-xs`}
                      />
                    )}
                    <button
                      onClick={() => setDraftFilters((prev) => prev.filter((_, i) => i !== idx))}
                      className="rounded p-1.5 text-[#A1A1AA] hover:text-red-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </Card>

          {draftCharts.length === 0 ? (
            <EmptyState
              title="This dashboard has no charts yet"
              description="Open the Visualizations tab and click 'Save to Dashboard' to pin interactive charts here."
              action={<Badge tone="purple">Linked to {activeDash.dataset_name || 'dataset'}</Badge>}
            />
          ) : (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              {draftCharts.map((item) => (
                <DashboardChartCard
                  key={item.id}
                  datasetId={activeDash.dataset_id}
                  item={item}
                  globalFilters={draftFilters}
                  onRename={(t) =>
                    setDraftCharts((prev) => prev.map((c) => (c.id === item.id ? { ...c, title: t } : c)))
                  }
                  onToggleWidth={() =>
                    setDraftCharts((prev) =>
                      prev.map((c) =>
                        c.id === item.id ? { ...c, width: c.width === 'full' ? 'half' : 'full' } : c,
                      ),
                    )
                  }
                  onRemove={() => setDraftCharts((prev) => prev.filter((c) => c.id !== item.id))}
                />
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}
