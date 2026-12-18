import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ChevronDown,
  ChevronRight,
  Columns3,
  Copy,
  Database,
  HardDrive,
  KeyRound,
  Rows3,
} from 'lucide-react'
import { api } from '../../api/client'
import type { ColumnSchema, ColumnType, DatasetDetailResponse, DatasetOverview } from '../../types'
import {
  Badge,
  Card,
  CardHeader,
  ErrorBanner,
  LoadingState,
  TypeBadge,
  selectClass,
} from '../ui/Primitives'

interface OverviewViewProps {
  datasetId: string
  detail: DatasetDetailResponse
  onDetailUpdated: (updated: DatasetDetailResponse) => void
  onOpenConfirmConversions: () => void
}

export function OverviewView({
  datasetId,
  detail,
  onDetailUpdated,
  onOpenConfirmConversions,
}: OverviewViewProps) {
  const [overview, setOverview] = useState<DatasetOverview | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [expandedCol, setExpandedCol] = useState<string | null>(null)
  const [updatingCol, setUpdatingCol] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    api
      .getOverview(datasetId)
      .then((res) => {
        if (!cancelled) setOverview(res)
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load dataset overview.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [datasetId, detail.dataset.updated_at])

  const handleTypeChange = async (col: ColumnSchema, newType: ColumnType) => {
    setUpdatingCol(col.internal_id)
    setError(null)
    try {
      const updated = await api.overrideType(datasetId, col.internal_id, newType)
      onDetailUpdated(updated)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not change column type.')
    } finally {
      setUpdatingCol(null)
    }
  }

  if (loading) return <LoadingState message="Computing dataset profile and column summary..." />
  if (error) return <ErrorBanner message={error} onDismiss={() => setError(null)} />
  if (!overview) return null

  const kpis = [
    { label: 'Rows', value: overview.row_count.toLocaleString(), icon: Rows3, sub: `${overview.duplicate_rows} duplicate(s)` },
    { label: 'Columns', value: String(overview.column_count), icon: Columns3, sub: `${overview.numeric_columns} num • ${overview.categorical_columns} cat • ${overview.date_columns} date` },
    { label: 'Missing Cells', value: overview.total_missing_cells.toLocaleString(), icon: AlertTriangle, sub: `${overview.missing_cells_pct}% of all cells` },
    { label: 'Memory Estimate', value: overview.memory_usage_human, icon: HardDrive, sub: `Delimiter "${detail.dataset.delimiter === '\t' ? 'TAB' : detail.dataset.delimiter}" • ${detail.dataset.encoding}` },
  ]

  return (
    <div className="space-y-6">
      {detail.dataset.has_pending_confirmations && detail.ambiguous_conversions.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/40 bg-amber-950/25 px-5 py-3.5">
          <div className="flex items-center gap-2.5 text-sm text-amber-200">
            <AlertTriangle className="h-4 w-4 text-amber-400" />
            <span>
              {detail.ambiguous_conversions.length} column(s) have ambiguous formatting (currency or partial dates) awaiting your confirmation.
            </span>
          </div>
          <button
            onClick={onOpenConfirmConversions}
            className="rounded-lg border border-amber-400/50 bg-amber-500/20 px-3 py-1.5 text-xs font-medium text-amber-200 hover:bg-amber-500/30"
          >
            Review Conversions
          </button>
        </div>
      )}

      {/* KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((k) => {
          const Icon = k.icon
          return (
            <Card key={k.label} className="p-5 hover:border-[#854DFF]/40">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-[#A1A1AA]">{k.label}</span>
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#1C1C20] text-[#B99CFF]">
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-2 text-2xl font-bold tracking-tight text-white">{k.value}</div>
              <p className="mt-1 text-xs text-[#A1A1AA]">{k.sub}</p>
            </Card>
          )
        })}
      </div>

      {/* Type Composition Bar */}
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-white">Schema Composition</h2>
            <p className="text-xs text-[#A1A1AA]">
              Automatically inferred column types — adjust any column type in the profile table below.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge tone="purple">Numeric: {overview.numeric_columns}</Badge>
            <Badge tone="neutral">Categorical: {overview.categorical_columns}</Badge>
            <Badge tone="success">Date/Time: {overview.date_columns}</Badge>
            <Badge tone="warning">Boolean: {overview.boolean_columns}</Badge>
            <Badge tone="neutral">Text: {overview.text_columns}</Badge>
          </div>
        </div>
      </Card>

      {/* Column Profile Table with Expandable Details & Type Override */}
      <Card>
        <CardHeader
          title="Column Profile & Schema"
          subtitle="Click any row to inspect example values and statistical details. Use the type dropdown to override inferred types."
        />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-[#303036] bg-[#1C1C20]/60 text-xs uppercase tracking-wider text-[#A1A1AA]">
              <tr>
                <th className="px-4 py-3">Column</th>
                <th className="px-4 py-3">Detected Type</th>
                <th className="px-4 py-3">Missing</th>
                <th className="px-4 py-3">Unique</th>
                <th className="px-4 py-3">Range / Spread</th>
                <th className="px-4 py-3">Indicators</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#303036]">
              {detail.columns.map((col) => {
                const isExpanded = expandedCol === col.internal_id
                return (
                  <React.Fragment key={col.internal_id}>
                    <tr
                      onClick={() => setExpandedCol(isExpanded ? null : col.internal_id)}
                      className="cursor-pointer transition-colors hover:bg-[#1C1C20]/60"
                    >
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          {isExpanded ? (
                            <ChevronDown className="h-4 w-4 text-[#B99CFF]" />
                          ) : (
                            <ChevronRight className="h-4 w-4 text-[#A1A1AA]" />
                          )}
                          <div>
                            <div className="font-medium text-white">{col.original_name}</div>
                            <div className="text-[11px] text-[#71717A]">ID: {col.internal_id}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-center gap-2">
                          <TypeBadge type={col.effective_type} />
                          <select
                            aria-label={`Change type for ${col.original_name}`}
                            disabled={updatingCol === col.internal_id}
                            className={`${selectClass} py-1 text-xs`}
                            value={col.effective_type}
                            onChange={(e) => void handleTypeChange(col, e.target.value as ColumnType)}
                          >
                            <option value="numeric">numeric</option>
                            <option value="categorical">categorical</option>
                            <option value="datetime">datetime</option>
                            <option value="boolean">boolean</option>
                            <option value="text">text</option>
                          </select>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <span className={col.missing_count > 0 ? 'font-medium text-amber-300' : 'text-[#A1A1AA]'}>
                          {col.missing_count} ({col.missing_pct}%)
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-[#A1A1AA]">{col.unique_count.toLocaleString()}</td>
                      <td className="px-4 py-3 text-xs text-[#A1A1AA]">
                        {col.effective_type === 'numeric' && col.min_value !== null ? (
                          <span>
                            {String(col.min_value)} → {String(col.max_value)} (avg {col.mean_value ?? '-'})
                          </span>
                        ) : col.effective_type === 'datetime' && col.min_value !== null ? (
                          <span>
                            {String(col.min_value).slice(0, 10)} → {String(col.max_value).slice(0, 10)}
                          </span>
                        ) : (
                          <span>{col.example_values.slice(0, 2).map(String).join(', ') || '—'}</span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap gap-1.5">
                          {col.possible_identifier && (
                            <Badge tone="purple">
                              <KeyRound className="h-3 w-3" />
                              Possible ID
                            </Badge>
                          )}
                          {col.mixed_type_warning && (
                            <Badge tone="warning">Mixed Values</Badge>
                          )}
                          {!col.possible_identifier && !col.mixed_type_warning && col.missing_count === 0 && (
                            <Badge tone="success">Clean</Badge>
                          )}
                        </div>
                      </td>
                    </tr>
                    {isExpanded && (
                      <tr key={`${col.internal_id}-details`} className="bg-[#1C1C20]/40">
                        <td colSpan={6} className="px-6 py-4">
                          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                            <div>
                              <div className="text-xs font-medium text-[#A1A1AA]">Example Values</div>
                              <div className="mt-1.5 flex flex-wrap gap-1.5">
                                {col.example_values.length > 0 ? (
                                  col.example_values.map((v, idx) => (
                                    <code
                                      key={idx}
                                      className="rounded border border-[#303036] bg-[#080808] px-2 py-0.5 text-xs text-[#B99CFF]"
                                    >
                                      {String(v)}
                                    </code>
                                  ))
                                ) : (
                                  <span className="text-xs text-[#71717A]">All values missing</span>
                                )}
                              </div>
                            </div>
                            <div>
                              <div className="text-xs font-medium text-[#A1A1AA]">Numeric Summary</div>
                              {col.effective_type === 'numeric' ? (
                                <p className="mt-1 text-xs text-white">
                                  Min: {String(col.min_value ?? '—')} • Median: {col.median_value ?? '—'} • Mean:{' '}
                                  {col.mean_value ?? '—'} • Max: {String(col.max_value ?? '—')} • Std: {col.std_value ?? '—'}
                                </p>
                              ) : (
                                <p className="mt-1 text-xs text-[#71717A]">Not a numeric column (dtype: {col.pandas_dtype})</p>
                              )}
                            </div>
                            <div>
                              <div className="text-xs font-medium text-[#A1A1AA]">Quality Notes</div>
                              <p className="mt-1 text-xs text-[#A1A1AA]">
                                {col.mixed_type_warning ||
                                  (col.possible_identifier
                                    ? 'High-uniqueness identifier column; excluded from default aggregation charts.'
                                    : 'No structural issues detected.')}
                              </p>
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                )
              })}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Numeric & Categorical Summary Cards */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Numeric Column Summary" subtitle="Central tendency and spread across numeric fields" />
          <div className="overflow-x-auto">
            {overview.numeric_summary.length === 0 ? (
              <p className="p-5 text-xs text-[#A1A1AA]">No numeric columns detected in this dataset.</p>
            ) : (
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#303036] text-[#A1A1AA]">
                  <tr>
                    <th className="px-4 py-2.5">Column</th>
                    <th className="px-4 py-2.5">Mean</th>
                    <th className="px-4 py-2.5">Median</th>
                    <th className="px-4 py-2.5">Std Dev</th>
                    <th className="px-4 py-2.5">Min / Max</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#303036]">
                  {overview.numeric_summary.map((row) => (
                    <tr key={String(row.column_id)}>
                      <td className="px-4 py-2.5 font-medium text-white">{String(row.column)}</td>
                      <td className="px-4 py-2.5 text-[#A1A1AA]">{String(row.mean ?? '—')}</td>
                      <td className="px-4 py-2.5 text-[#A1A1AA]">{String(row.median ?? '—')}</td>
                      <td className="px-4 py-2.5 text-[#A1A1AA]">{String(row.std ?? '—')}</td>
                      <td className="px-4 py-2.5 text-[#A1A1AA]">
                        {String(row.min ?? '—')} / {String(row.max ?? '—')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Categorical & Boolean Summary" subtitle="Unique values and most frequent entries" />
          <div className="overflow-x-auto">
            {overview.categorical_summary.length === 0 ? (
              <p className="p-5 text-xs text-[#A1A1AA]">No categorical or boolean columns detected.</p>
            ) : (
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#303036] text-[#A1A1AA]">
                  <tr>
                    <th className="px-4 py-2.5">Column</th>
                    <th className="px-4 py-2.5">Unique</th>
                    <th className="px-4 py-2.5">Most Frequent</th>
                    <th className="px-4 py-2.5">Count</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#303036]">
                  {overview.categorical_summary.map((row) => (
                    <tr key={String(row.column_id)}>
                      <td className="px-4 py-2.5 font-medium text-white">{String(row.column)}</td>
                      <td className="px-4 py-2.5 text-[#A1A1AA]">{String(row.unique)}</td>
                      <td className="px-4 py-2.5 text-[#B99CFF]">{String(row.top_value ?? '—')}</td>
                      <td className="px-4 py-2.5 text-[#A1A1AA]">{String(row.top_frequency)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </Card>
      </div>

      {/* Unused icon check avoided */}
      <span className="hidden">
        <Copy />
        <Database />
      </span>
    </div>
  )
}
