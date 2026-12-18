import { useEffect, useState } from 'react'
import { CheckCircle2, Eye, History, RotateCcw, Sparkles, Undo2, Wrench } from 'lucide-react'
import { api } from '../../api/client'
import type {
  ColumnSchema,
  ColumnType,
  OperationHistoryEntry,
  QualityReport,
  TransformOperationType,
  TransformResponse,
} from '../../types'
import {
  Badge,
  Button,
  Card,
  CardHeader,
  ErrorBanner,
  LoadingState,
  TypeBadge,
  inputClass,
  selectClass,
} from '../ui/Primitives'

interface QualityViewProps {
  datasetId: string
  columns: ColumnSchema[]
  refreshKey: string
  onDatasetMutated: () => void
}

const OPERATIONS: Array<{ id: TransformOperationType; label: string; description: string }> = [
  { id: 'remove_duplicates', label: 'Remove duplicate rows', description: 'Keep the first occurrence of identical rows.' },
  { id: 'drop_missing_rows', label: 'Drop rows with missing values', description: 'Remove rows that have missing cells in selected columns (or any column).' },
  { id: 'fill_numeric_median', label: 'Fill numeric missing with median', description: 'Replace missing numeric values with the column median.' },
  { id: 'fill_numeric_mean', label: 'Fill numeric missing with mean', description: 'Replace missing numeric values with the column average.' },
  { id: 'fill_categorical_mode', label: 'Fill categorical missing with mode', description: 'Replace missing text/category values with the most common value.' },
  { id: 'trim_whitespace', label: 'Trim whitespace', description: 'Remove leading and trailing spaces from text/category cells.' },
  { id: 'rename_column', label: 'Rename column', description: 'Give a column a clearer business display name.' },
  { id: 'change_type', label: 'Change data type', description: 'Convert a column to numeric, datetime, categorical, boolean, or text.' },
  { id: 'remove_columns', label: 'Remove selected columns', description: 'Drop unneeded columns from the working copy.' },
]

export function QualityView({
  datasetId,
  columns,
  refreshKey,
  onDatasetMutated,
}: QualityViewProps) {
  const [report, setReport] = useState<QualityReport | null>(null)
  const [history, setHistory] = useState<OperationHistoryEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [statusMsg, setStatusMsg] = useState<string | null>(null)

  // Transform builder state
  const [op, setOp] = useState<TransformOperationType>('remove_duplicates')
  const [selectedCols, setSelectedCols] = useState<string[]>([])
  const [newName, setNewName] = useState('')
  const [newType, setNewType] = useState<ColumnType>('numeric')
  const [preview, setPreview] = useState<TransformResponse | null>(null)
  const [busy, setBusy] = useState(false)

  const loadAll = async () => {
    setLoading(true)
    setError(null)
    try {
      const [q, h] = await Promise.all([api.getQuality(datasetId), api.getHistory(datasetId)])
      setReport(q)
      setHistory(h)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load data quality report.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadAll()
    setPreview(null)
  }, [datasetId, refreshKey])

  const runTransform = async (previewOnly: boolean) => {
    setError(null)
    setStatusMsg(null)
    setBusy(true)
    try {
      const params: Record<string, unknown> = {}
      if (op === 'rename_column') params.new_name = newName
      if (op === 'change_type') params.new_type = newType

      const colsToSend =
        (op === 'rename_column' || op === 'change_type') && selectedCols.length === 0 && columns[0]
          ? [columns[0].internal_id]
          : selectedCols

      const res = await api.transform(datasetId, {
        operation: op,
        columns: colsToSend,
        params,
        preview_only: previewOnly,
      })
      if (previewOnly) {
        setPreview(res)
      } else {
        setPreview(null)
        setStatusMsg(res.summary)
        setHistory(res.history)
        onDatasetMutated()
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Transformation failed.')
    } finally {
      setBusy(false)
    }
  }

  const handleUndo = async () => {
    setBusy(true)
    setError(null)
    try {
      const h = await api.undoTransform(datasetId)
      setHistory(h)
      setStatusMsg('Reverted the last transformation.')
      onDatasetMutated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not undo operation.')
    } finally {
      setBusy(false)
    }
  }

  const handleReset = async () => {
    setBusy(true)
    setError(null)
    try {
      const h = await api.resetDataset(datasetId)
      setHistory(h)
      setPreview(null)
      setStatusMsg('Working dataset reset to the original uploaded CSV.')
      onDatasetMutated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not reset dataset.')
    } finally {
      setBusy(false)
    }
  }

  if (loading && !report) return <LoadingState message="Inspecting data quality..." />
  if (!report) return error ? <ErrorBanner message={error} /> : null

  return (
    <div className="space-y-6">
      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}
      {statusMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-950/30 px-4 py-3 text-sm text-emerald-200">
          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          <span>{statusMsg}</span>
        </div>
      )}

      {/* Quality Summary KPIs */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Card className="p-4">
          <div className="text-xs text-[#A1A1AA]">Duplicate Rows</div>
          <div className="mt-1 text-xl font-bold text-white">{report.duplicate_rows}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-[#A1A1AA]">Missing Cells</div>
          <div className="mt-1 text-xl font-bold text-white">{report.total_missing_cells}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-[#A1A1AA]">Constant Columns</div>
          <div className="mt-1 text-xl font-bold text-white">{report.constant_columns.length}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-[#A1A1AA]">High Cardinality</div>
          <div className="mt-1 text-xl font-bold text-white">{report.high_cardinality_columns.length}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-[#A1A1AA]">Mixed / Bad Dates</div>
          <div className="mt-1 text-xl font-bold text-white">
            {report.mixed_type_columns.length + report.suspicious_date_columns.length}
          </div>
        </Card>
      </div>

      {/* Quality Diagnostics Table */}
      <Card>
        <CardHeader
          title="Column-Level Quality Diagnostics"
          subtitle="Missingness, constant flags, high cardinality, numeric outliers (IQR), and mixed-type alerts"
        />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#303036] bg-[#1C1C20]/70 text-[#A1A1AA]">
              <tr>
                <th className="px-4 py-3">Column</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Missing</th>
                <th className="px-4 py-3">Unique</th>
                <th className="px-4 py-3">Outliers (IQR)</th>
                <th className="px-4 py-3">Flags &amp; Findings</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#303036]">
              {report.columns.map((c) => (
                <tr key={c.column_id} className="hover:bg-[#1C1C20]/40">
                  <td className="px-4 py-3 font-medium text-white">{c.original_name}</td>
                  <td className="px-4 py-3">
                    <TypeBadge type={c.effective_type} />
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-[#1C1C20]">
                        <div
                          className="h-full rounded-full bg-[#854DFF]"
                          style={{ width: `${Math.min(100, c.missing_pct)}%` }}
                        />
                      </div>
                      <span className={c.missing_count > 0 ? 'text-amber-300' : 'text-[#A1A1AA]'}>
                        {c.missing_count} ({c.missing_pct}%)
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-[#A1A1AA]">{c.unique_count}</td>
                  <td className="px-4 py-3 text-[#A1A1AA]">{c.outlier_count}</td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1.5">
                      {c.is_constant && <Badge tone="warning">Constant Value</Badge>}
                      {c.is_high_cardinality && <Badge tone="neutral">High Cardinality</Badge>}
                      {c.mixed_type_issue && <Badge tone="warning">{c.mixed_type_issue}</Badge>}
                      {c.suspicious_date_count > 0 && (
                        <Badge tone="danger">{c.suspicious_date_count} Suspicious Date(s)</Badge>
                      )}
                      {!c.is_constant &&
                        !c.is_high_cardinality &&
                        !c.mixed_type_issue &&
                        c.suspicious_date_count === 0 &&
                        c.missing_count === 0 && <Badge tone="success">Healthy</Badge>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Safe Working-Copy Cleaning Studio + Operation History */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Safe Data Cleaning Workbench"
            subtitle="All edits apply only to your working copy. The original uploaded CSV is preserved untouched."
            action={
              <div className="flex gap-2">
                <Button size="sm" variant="secondary" disabled={busy || history.length === 0} onClick={handleUndo}>
                  <Undo2 className="h-3.5 w-3.5" />
                  Undo
                </Button>
                <Button size="sm" variant="danger" disabled={busy || history.length === 0} onClick={handleReset}>
                  <RotateCcw className="h-3.5 w-3.5" />
                  Reset Original
                </Button>
              </div>
            }
          />
          <div className="space-y-4 p-5">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#A1A1AA]">Cleaning Operation</label>
                <select
                  aria-label="Cleaning operation"
                  className={`${selectClass} w-full`}
                  value={op}
                  onChange={(e) => {
                    setOp(e.target.value as TransformOperationType)
                    setPreview(null)
                  }}
                >
                  {OPERATIONS.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.label}
                    </option>
                  ))}
                </select>
                <p className="mt-1.5 text-xs text-[#A1A1AA]">
                  {OPERATIONS.find((o) => o.id === op)?.description}
                </p>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#A1A1AA]">
                  Target Columns {op === 'rename_column' || op === 'change_type' ? '(select 1)' : '(optional — defaults to all applicable)'}
                </label>
                <select
                  multiple={op !== 'rename_column' && op !== 'change_type'}
                  aria-label="Target columns"
                  className={`${selectClass} w-full ${op === 'rename_column' || op === 'change_type' ? '' : 'h-28'}`}
                  value={op === 'rename_column' || op === 'change_type' ? selectedCols[0] || columns[0]?.internal_id || '' : selectedCols}
                  onChange={(e) => {
                    if (op === 'rename_column' || op === 'change_type') {
                      setSelectedCols([e.target.value])
                    } else {
                      const vals = Array.from(e.target.selectedOptions).map((o) => o.value)
                      setSelectedCols(vals)
                    }
                  }}
                >
                  {columns.map((c) => (
                    <option key={c.internal_id} value={c.internal_id}>
                      {c.original_name} ({c.effective_type})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {op === 'rename_column' && (
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#A1A1AA]">New Column Name</label>
                <input
                  type="text"
                  placeholder="Enter new column display name"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className={`${inputClass} w-full max-w-sm`}
                />
              </div>
            )}

            {op === 'change_type' && (
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#A1A1AA]">Target Data Type</label>
                <select
                  value={newType}
                  onChange={(e) => setNewType(e.target.value as ColumnType)}
                  className={selectClass}
                >
                  <option value="numeric">numeric</option>
                  <option value="categorical">categorical</option>
                  <option value="datetime">datetime</option>
                  <option value="boolean">boolean</option>
                  <option value="text">text</option>
                </select>
              </div>
            )}

            <div className="flex flex-wrap gap-2.5 pt-1">
              <Button variant="secondary" disabled={busy} onClick={() => void runTransform(true)}>
                <Eye className="h-4 w-4" />
                Preview Impact
              </Button>
              <Button variant="primary" disabled={busy} onClick={() => void runTransform(false)}>
                <Wrench className="h-4 w-4" />
                Apply to Working Copy
              </Button>
            </div>

            {preview && (
              <div className="mt-4 rounded-xl border border-[#854DFF]/40 bg-[#1C1C20] p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-sm font-semibold text-white">
                    <Sparkles className="h-4 w-4 text-[#B99CFF]" />
                    <span>Preview: {preview.summary}</span>
                  </div>
                  <Badge tone="purple">
                    Rows: {preview.rows_before} → {preview.rows_after} | Cols: {preview.cols_before} → {preview.cols_after}
                  </Badge>
                </div>
                {preview.sample_rows.length > 0 && (
                  <div className="mt-3 max-h-48 overflow-auto rounded-lg border border-[#303036]">
                    <table className="w-full text-left text-[11px]">
                      <thead className="bg-[#141414] text-[#A1A1AA]">
                        <tr>
                          {Object.keys(preview.sample_rows[0]).map((k) => (
                            <th key={k} className="whitespace-nowrap px-3 py-2">
                              {k}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#303036]">
                        {preview.sample_rows.map((r, i) => (
                          <tr key={i}>
                            {Object.values(r).map((v, j) => (
                              <td key={j} className="max-w-[160px] truncate px-3 py-1.5 text-white">
                                {v === null || v === undefined ? '—' : String(v)}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Operation History" subtitle="Tracked changes on your working copy" />
          <div className="p-4">
            {history.length === 0 ? (
              <div className="flex flex-col items-center py-8 text-center text-xs text-[#A1A1AA]">
                <History className="mb-2 h-5 w-5 text-[#71717A]" />
                No cleaning operations applied yet. Working copy matches the original upload.
              </div>
            ) : (
              <ol className="space-y-3">
                {history.map((h) => (
                  <li key={h.step} className="rounded-lg border border-[#303036] bg-[#1C1C20] p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[#B99CFF]">Step {h.step}</span>
                      <span className="text-[11px] text-[#71717A]">
                        {h.rows_before}→{h.rows_after} rows
                      </span>
                    </div>
                    <p className="mt-1 text-white">{h.description}</p>
                  </li>
                ))}
              </ol>
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}
