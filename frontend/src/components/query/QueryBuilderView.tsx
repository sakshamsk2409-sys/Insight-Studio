import { useState } from 'react'
import { Download, Play, Plus, Sparkles, Trash2 } from 'lucide-react'
import { api } from '../../api/client'
import type {
  AggregationFunc,
  AggregationSpec,
  ColumnSchema,
  FilterCondition,
  FilterOperator,
  NLQueryParseResponse,
  SortSpec,
  StructuredQueryRequest,
  StructuredQueryResponse,
} from '../../types'
import { PlotlyChart } from '../ui/PlotlyChart'
import {
  Badge,
  Button,
  Card,
  CardHeader,
  ErrorBanner,
  inputClass,
  selectClass,
} from '../ui/Primitives'

const FILTER_OPS: Array<{ id: FilterOperator; label: string; numericOnly?: boolean }> = [
  { id: 'eq', label: 'Equals' },
  { id: 'neq', label: 'Not equals' },
  { id: 'gt', label: 'Greater than' },
  { id: 'gte', label: 'Greater than or equal' },
  { id: 'lt', label: 'Less than' },
  { id: 'lte', label: 'Less than or equal' },
  { id: 'contains', label: 'Contains' },
  { id: 'starts_with', label: 'Starts with' },
  { id: 'ends_with', label: 'Ends with' },
  { id: 'in_list', label: 'In list (comma-separated)' },
  { id: 'between', label: 'Between' },
  { id: 'is_missing', label: 'Is missing' },
  { id: 'is_not_missing', label: 'Is not missing' },
]

const AGG_FUNCS: Array<{ id: AggregationFunc; label: string; numericOnly?: boolean }> = [
  { id: 'count', label: 'Count' },
  { id: 'sum', label: 'Sum', numericOnly: true },
  { id: 'avg', label: 'Average', numericOnly: true },
  { id: 'median', label: 'Median', numericOnly: true },
  { id: 'min', label: 'Minimum' },
  { id: 'max', label: 'Maximum' },
  { id: 'std', label: 'Std Dev', numericOnly: true },
  { id: 'nunique', label: 'Unique count' },
]

export function QueryBuilderView({
  datasetId,
  datasetName,
  columns,
}: {
  datasetId: string
  datasetName: string
  columns: ColumnSchema[]
}) {
  const [selectedColumns, setSelectedColumns] = useState<string[]>([])
  const [filters, setFilters] = useState<FilterCondition[]>([])
  const [filterLogic, setFilterLogic] = useState<'AND' | 'OR'>('AND')
  const [groupBy, setGroupBy] = useState<string[]>([])
  const [aggregations, setAggregations] = useState<AggregationSpec[]>([])
  const [sortBy, setSortBy] = useState<SortSpec[]>([])
  const [limit, setLimit] = useState(100)

  const [nlPrompt, setNlPrompt] = useState('')
  const [nlParse, setNlParse] = useState<NLQueryParseResponse | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<StructuredQueryResponse | null>(null)

  const schemaMap = Object.fromEntries(columns.map((c) => [c.internal_id, c]))

  const operatorsForColumn = (colId: string) => {
    const t = schemaMap[colId]?.effective_type || 'text'
    if (t === 'numeric' || t === 'datetime') {
      return FILTER_OPS.filter((o) => !['contains', 'starts_with', 'ends_with'].includes(o.id))
    }
    return FILTER_OPS.filter((o) => !['gt', 'gte', 'lt', 'lte', 'between'].includes(o.id))
  }

  const executeQuery = async (overrideReq?: StructuredQueryRequest) => {
    setError(null)
    setRunning(true)
    try {
      const payload: StructuredQueryRequest = overrideReq || {
        dataset_id: datasetId,
        columns: selectedColumns,
        filters,
        filter_logic: filterLogic,
        group_by: groupBy,
        aggregations,
        sort_by: sortBy,
        limit,
      }
      const res = await api.runQuery(payload)
      setResult(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Query execution failed.')
    } finally {
      setRunning(false)
    }
  }

  const handleParseNL = async (promptOverride?: string) => {
    const q = (promptOverride ?? nlPrompt).trim()
    if (!q) return
    setError(null)
    try {
      const parsed = await api.parseNL(datasetId, q)
      setNlParse(parsed)
      if (parsed.understood && parsed.structured_query) {
        const sq = parsed.structured_query
        setSelectedColumns(sq.columns || [])
        setFilters(sq.filters || [])
        setFilterLogic(sq.filter_logic || 'AND')
        setGroupBy(sq.group_by || [])
        setAggregations(sq.aggregations || [])
        setSortBy(sq.sort_by || [])
        setLimit(sq.limit || 100)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not parse natural-language query.')
    }
  }

  const downloadResultCsv = () => {
    if (!result || result.rows.length === 0) return
    const headers = result.columns.map((c) => `"${(result.column_labels[c] || c).replace(/"/g, '""')}"`)
    const lines = [headers.join(',')]
    for (const row of result.rows) {
      const vals = result.columns.map((c) => {
        const v = row[c]
        if (v === null || v === undefined) return ''
        return `"${String(v).replace(/"/g, '""')}"`
      })
      lines.push(vals.join(','))
    }
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${datasetName.replace(/\s+/g, '_')}_query_results.csv`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      {/* Natural Language Analytics Bar */}
      <Card>
        <CardHeader
          title="Ask a Question in Plain English (Optional Local NL Parser)"
          subtitle="Translates recognized column names and operations into the structured query builder below — no external API key required."
        />
        <div className="space-y-3 p-5">
          <div className="flex flex-wrap gap-2">
            <input
              type="text"
              aria-label="Natural language question"
              placeholder='Try: "Show total revenue by region" or "Filter records where amount is above 5000"'
              value={nlPrompt}
              onChange={(e) => setNlPrompt(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') void handleParseNL()
              }}
              className={`${inputClass} min-w-[260px] flex-1`}
            />
            <Button variant="primary" onClick={() => void handleParseNL()}>
              <Sparkles className="h-4 w-4" />
              Interpret Question
            </Button>
          </div>

          {nlParse && (
            <div
              className={`rounded-xl border p-4 text-xs ${
                nlParse.understood
                  ? 'border-[#854DFF]/50 bg-[#854DFF]/10'
                  : nlParse.ambiguous
                    ? 'border-amber-500/50 bg-amber-950/25'
                    : 'border-red-500/40 bg-red-950/25'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-white">{nlParse.explanation}</span>
                {nlParse.understood && nlParse.structured_query && (
                  <Button
                    size="sm"
                    variant="primary"
                    onClick={() => void executeQuery(nlParse.structured_query!)}
                  >
                    <Play className="h-3.5 w-3.5" />
                    Execute Interpreted Query
                  </Button>
                )}
              </div>
              {nlParse.unsupported_reason && (
                <p className="mt-1.5 text-[#A1A1AA]">{nlParse.unsupported_reason}</p>
              )}
              {nlParse.ambiguous && nlParse.clarification_prompt && (
                <div className="mt-2 space-y-2">
                  <p className="text-amber-200">{nlParse.clarification_prompt}</p>
                  <div className="flex flex-wrap gap-2">
                    {nlParse.options.map((opt, i) => (
                      <Button
                        key={i}
                        size="sm"
                        variant="secondary"
                        onClick={() => {
                          const refined = `${nlPrompt} ${opt.label}`
                          setNlPrompt(refined)
                          void handleParseNL(refined)
                        }}
                      >
                        {opt.label}
                      </Button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </Card>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {/* Visual Structured Query Builder */}
      <Card>
        <CardHeader
          title={`Visual Query Builder — ${datasetName}`}
          subtitle="All dropdowns adapt automatically to your dataset's actual columns and types"
          action={
            <Button variant="primary" disabled={running} onClick={() => void executeQuery()}>
              <Play className="h-4 w-4" />
              {running ? 'Running...' : 'Run Query'}
            </Button>
          }
        />
        <div className="space-y-5 p-5 text-xs">
          {/* Columns & Group By */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div>
              <label className="mb-1.5 block font-medium text-[#A1A1AA]">
                Select Columns (leave empty for all)
              </label>
              <select
                multiple
                aria-label="Select query columns"
                className={`${selectClass} h-28 w-full text-xs`}
                value={selectedColumns}
                onChange={(e) =>
                  setSelectedColumns(Array.from(e.target.selectedOptions).map((o) => o.value))
                }
              >
                {columns.map((c) => (
                  <option key={c.internal_id} value={c.internal_id}>
                    {c.original_name} ({c.effective_type})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block font-medium text-[#A1A1AA]">Group By (optional)</label>
              <select
                multiple
                aria-label="Group by columns"
                className={`${selectClass} h-28 w-full text-xs`}
                value={groupBy}
                onChange={(e) => setGroupBy(Array.from(e.target.selectedOptions).map((o) => o.value))}
              >
                {columns.map((c) => (
                  <option key={c.internal_id} value={c.internal_id}>
                    {c.original_name} ({c.effective_type})
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-3">
              <div>
                <label className="mb-1.5 block font-medium text-[#A1A1AA]">Sort By</label>
                <div className="flex gap-2">
                  <select
                    aria-label="Sort column"
                    className={`${selectClass} flex-1 text-xs`}
                    value={sortBy[0]?.column_id || ''}
                    onChange={(e) =>
                      setSortBy(
                        e.target.value ? [{ column_id: e.target.value, direction: sortBy[0]?.direction || 'desc' }] : [],
                      )
                    }
                  >
                    <option value="">None</option>
                    {columns.map((c) => (
                      <option key={c.internal_id} value={c.internal_id}>
                        {c.original_name}
                      </option>
                    ))}
                    {aggregations.map((a, i) => {
                      const alias = a.alias || `${a.func}_${a.column_id}_${i}`
                      return (
                        <option key={alias} value={alias}>
                          Agg: {a.func}({schemaMap[a.column_id]?.original_name})
                        </option>
                      )
                    })}
                  </select>
                  <select
                    aria-label="Sort direction"
                    className={`${selectClass} w-24 text-xs`}
                    value={sortBy[0]?.direction || 'desc'}
                    onChange={(e) =>
                      sortBy[0] &&
                      setSortBy([{ column_id: sortBy[0].column_id, direction: e.target.value as 'asc' | 'desc' }])
                    }
                  >
                    <option value="desc">Desc</option>
                    <option value="asc">Asc</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="mb-1.5 block font-medium text-[#A1A1AA]">Row Limit</label>
                <input
                  type="number"
                  min={1}
                  max={5000}
                  value={limit}
                  onChange={(e) => setLimit(Math.max(1, Math.min(5000, Number(e.target.value) || 100)))}
                  className={`${inputClass} w-full text-xs`}
                />
              </div>
            </div>
          </div>

          {/* Filter Conditions */}
          <div className="rounded-xl border border-[#303036] bg-[#1C1C20]/50 p-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-3">
                <span className="font-semibold text-white">Filter Conditions</span>
                {filters.length > 1 && (
                  <select
                    aria-label="Filter logic"
                    value={filterLogic}
                    onChange={(e) => setFilterLogic(e.target.value as 'AND' | 'OR')}
                    className={`${selectClass} py-1 text-xs`}
                  >
                    <option value="AND">Match ALL (AND)</option>
                    <option value="OR">Match ANY (OR)</option>
                  </select>
                )}
              </div>
              <Button
                size="sm"
                variant="secondary"
                onClick={() =>
                  columns[0] &&
                  setFilters((prev) => [
                    ...prev,
                    { column_id: columns[0].internal_id, operator: 'eq', value: '' },
                  ])
                }
              >
                <Plus className="h-3.5 w-3.5" />
                Add Filter
              </Button>
            </div>

            {filters.length === 0 ? (
              <p className="text-[#A1A1AA]">No filters added (evaluating all rows).</p>
            ) : (
              <div className="space-y-2">
                {filters.map((f, idx) => {
                  const ops = operatorsForColumn(f.column_id)
                  return (
                    <div key={idx} className="flex flex-wrap items-center gap-2">
                      <select
                        className={`${selectClass} min-w-[180px] text-xs`}
                        value={f.column_id}
                        onChange={(e) => {
                          const next = [...filters]
                          const validOps = operatorsForColumn(e.target.value)
                          const opOk = validOps.some((o) => o.id === f.operator)
                          next[idx] = {
                            ...f,
                            column_id: e.target.value,
                            operator: opOk ? f.operator : validOps[0].id,
                          }
                          setFilters(next)
                        }}
                      >
                        {columns.map((c) => (
                          <option key={c.internal_id} value={c.internal_id}>
                            {c.original_name} ({c.effective_type})
                          </option>
                        ))}
                      </select>

                      <select
                        className={`${selectClass} min-w-[160px] text-xs`}
                        value={f.operator}
                        onChange={(e) => {
                          const next = [...filters]
                          next[idx] = { ...f, operator: e.target.value as FilterOperator }
                          setFilters(next)
                        }}
                      >
                        {ops.map((o) => (
                          <option key={o.id} value={o.id}>
                            {o.label}
                          </option>
                        ))}
                      </select>

                      {f.operator !== 'is_missing' && f.operator !== 'is_not_missing' && (
                        <input
                          type="text"
                          placeholder={f.operator === 'in_list' ? 'val1, val2' : 'Value'}
                          value={String(f.value ?? '')}
                          onChange={(e) => {
                            const next = [...filters]
                            next[idx] = { ...f, value: e.target.value }
                            setFilters(next)
                          }}
                          className={`${inputClass} min-w-[140px] flex-1 text-xs`}
                        />
                      )}

                      {f.operator === 'between' && (
                        <input
                          type="text"
                          placeholder="And value"
                          value={String(f.value_to ?? '')}
                          onChange={(e) => {
                            const next = [...filters]
                            next[idx] = { ...f, value_to: e.target.value }
                            setFilters(next)
                          }}
                          className={`${inputClass} min-w-[120px] text-xs`}
                        />
                      )}

                      <button
                        aria-label="Delete filter"
                        onClick={() => setFilters((prev) => prev.filter((_, i) => i !== idx))}
                        className="rounded-lg p-1.5 text-[#A1A1AA] hover:bg-[#141414] hover:text-red-300"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  )
                })}
              </div>
            )}
          </div>

          {/* Aggregations */}
          <div className="rounded-xl border border-[#303036] bg-[#1C1C20]/50 p-4">
            <div className="mb-3 flex items-center justify-between">
              <span className="font-semibold text-white">Aggregations</span>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  const firstNum = columns.find((c) => c.effective_type === 'numeric') || columns[0]
                  if (!firstNum) return
                  setAggregations((prev) => [
                    ...prev,
                    {
                      column_id: firstNum.internal_id,
                      func: firstNum.effective_type === 'numeric' ? 'sum' : 'count',
                    },
                  ])
                }}
              >
                <Plus className="h-3.5 w-3.5" />
                Add Metric
              </Button>
            </div>
            {aggregations.length === 0 ? (
              <p className="text-[#A1A1AA]">No aggregations added (returning individual rows).</p>
            ) : (
              <div className="space-y-2">
                {aggregations.map((a, idx) => {
                  const isNum = schemaMap[a.column_id]?.effective_type === 'numeric'
                  const availFuncs = AGG_FUNCS.filter((fn) => isNum || !fn.numericOnly)
                  return (
                    <div key={idx} className="flex flex-wrap items-center gap-2">
                      <select
                        className={`${selectClass} text-xs`}
                        value={a.func}
                        onChange={(e) => {
                          const next = [...aggregations]
                          next[idx] = { ...a, func: e.target.value as AggregationFunc }
                          setAggregations(next)
                        }}
                      >
                        {availFuncs.map((fn) => (
                          <option key={fn.id} value={fn.id}>
                            {fn.label}
                          </option>
                        ))}
                      </select>
                      <select
                        className={`${selectClass} min-w-[200px] text-xs`}
                        value={a.column_id}
                        onChange={(e) => {
                          const next = [...aggregations]
                          const colType = schemaMap[e.target.value]?.effective_type
                          const validFunc = colType === 'numeric' || !['sum', 'avg', 'median', 'std'].includes(a.func)
                          next[idx] = {
                            ...a,
                            column_id: e.target.value,
                            func: validFunc ? a.func : 'count',
                          }
                          setAggregations(next)
                        }}
                      >
                        {columns.map((c) => (
                          <option key={c.internal_id} value={c.internal_id}>
                            {c.original_name} ({c.effective_type})
                          </option>
                        ))}
                      </select>
                      <button
                        aria-label="Remove aggregation"
                        onClick={() => setAggregations((prev) => prev.filter((_, i) => i !== idx))}
                        className="rounded-lg p-1.5 text-[#A1A1AA] hover:text-red-300"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>
      </Card>

      {/* Query Results */}
      {result && (
        <Card>
          <CardHeader
            title="Query Results"
            subtitle={result.summary_english}
            action={
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="purple">{result.matching_rows.toLocaleString()} matching</Badge>
                <Badge tone="neutral">{result.execution_ms} ms</Badge>
                <Button size="sm" variant="secondary" onClick={downloadResultCsv}>
                  <Download className="h-3.5 w-3.5" />
                  Download CSV
                </Button>
              </div>
            }
          />
          <div className="space-y-6 p-5">
            {result.suggested_chart && result.rows.length > 0 && (
              <div className="rounded-xl border border-[#303036] bg-[#080808] p-4">
                <PlotlyChart
                  height={320}
                  exportName="query_chart"
                  data={[
                    {
                      type: result.suggested_chart.chart_type === 'line' ? 'scatter' : 'bar',
                      mode: result.suggested_chart.chart_type === 'line' ? 'lines+markers' : undefined,
                      x: result.rows.map((r) => r[result.suggested_chart!.x_key]),
                      y: result.rows.map((r) => r[result.suggested_chart!.y_key]),
                      marker: { color: '#854DFF' },
                      line: { color: '#854DFF', width: 2.5 },
                    },
                  ]}
                  layout={{
                    title: { text: 'Suggested Result Visualization', font: { color: '#FFFFFF', size: 14 } },
                    paper_bgcolor: '#080808',
                    plot_bgcolor: '#080808',
                    font: { color: '#A1A1AA' },
                    xaxis: { title: result.suggested_chart.x_label, gridcolor: '#232329' },
                    yaxis: { title: result.suggested_chart.y_label, gridcolor: '#232329' },
                    margin: { l: 52, r: 24, t: 44, b: 48 },
                  }}
                />
              </div>
            )}

            <div className="overflow-x-auto rounded-lg border border-[#303036]">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#303036] bg-[#1C1C20] text-[#A1A1AA]">
                  <tr>
                    {result.columns.map((c) => (
                      <th key={c} className="whitespace-nowrap px-4 py-3 font-semibold text-white">
                        {result.column_labels[c] || c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#303036]">
                  {result.rows.length === 0 ? (
                    <tr>
                      <td colSpan={result.columns.length} className="px-4 py-10 text-center text-[#A1A1AA]">
                        No rows matched this query.
                      </td>
                    </tr>
                  ) : (
                    result.rows.map((r, i) => (
                      <tr key={i} className="hover:bg-[#1C1C20]/40">
                        {result.columns.map((c) => (
                          <td key={c} className="max-w-[240px] truncate px-4 py-2.5 text-white">
                            {r[c] === null || r[c] === undefined ? '—' : String(r[c])}
                          </td>
                        ))}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </Card>
      )}
    </div>
  )
}
