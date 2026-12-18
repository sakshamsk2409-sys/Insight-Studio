import { useState } from 'react'
import { Download, FileCode, FileJson, FileSpreadsheet, FileText, Plus, Printer, Trash2 } from 'lucide-react'
import { api } from '../../api/client'
import type { ColumnSchema, DashboardRecord, FilterCondition, FilterOperator } from '../../types'
import { Button, Card, CardHeader, ErrorBanner, inputClass, selectClass } from '../ui/Primitives'

export function ReportsView({
  datasetId,
  datasetName,
  columns,
  dashboards,
}: {
  datasetId: string
  datasetName: string
  columns: ColumnSchema[]
  dashboards: DashboardRecord[]
}) {
  const [filters, setFilters] = useState<FilterCondition[]>([])
  const [filterLogic, setFilterLogic] = useState<'AND' | 'OR'>('AND')
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const datasetCharts = dashboards
    .filter((d) => d.dataset_id === datasetId)
    .flatMap((d) => d.charts.map((c) => ({ title: c.title, chart_type: c.config.chart_type })))

  const handleDownload = async (format: 'csv' | 'json' | 'html' | 'pdf', useFilters: boolean) => {
    setBusy(`${format}-${useFilters}`)
    setError(null)
    try {
      const safeName = datasetName.replace(/\s+/g, '_').toLowerCase()
      await api.downloadExport(
        datasetId,
        format,
        {
          filters: useFilters ? filters : [],
          filter_logic: filterLogic,
          selected_charts: datasetCharts,
        },
        `${safeName}_export.${format}`,
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export failed.')
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="space-y-6">
      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {/* Optional Filter Scope */}
      <Card>
        <CardHeader
          title="Export Scope & Filters"
          subtitle="Optionally apply filters before generating Filtered CSV, JSON Summary, HTML, or PDF reports"
          action={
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
          }
        />
        <div className="space-y-3 p-5 text-xs">
          {filters.length > 1 && (
            <select
              value={filterLogic}
              onChange={(e) => setFilterLogic(e.target.value as 'AND' | 'OR')}
              className={`${selectClass} py-1 text-xs`}
            >
              <option value="AND">Match ALL (AND)</option>
              <option value="OR">Match ANY (OR)</option>
            </select>
          )}
          {filters.length === 0 ? (
            <p className="text-[#A1A1AA]">No report filters active — exports include the full working dataset.</p>
          ) : (
            filters.map((f, idx) => (
              <div key={idx} className="flex flex-wrap items-center gap-2">
                <select
                  className={`${selectClass} text-xs`}
                  value={f.column_id}
                  onChange={(e) => {
                    const next = [...filters]
                    next[idx] = { ...f, column_id: e.target.value }
                    setFilters(next)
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
                    const next = [...filters]
                    next[idx] = { ...f, operator: e.target.value as FilterOperator }
                    setFilters(next)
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
                      const next = [...filters]
                      next[idx] = { ...f, value: e.target.value }
                      setFilters(next)
                    }}
                    placeholder="Value"
                    className={`${inputClass} w-44 text-xs`}
                  />
                )}
                <button
                  onClick={() => setFilters((prev) => prev.filter((_, i) => i !== idx))}
                  className="p-1 text-[#A1A1AA] hover:text-red-300"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </Card>

      {/* Export Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Card className="flex flex-col justify-between p-5">
          <div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#854DFF]/15 text-[#B99CFF]">
              <FileSpreadsheet className="h-5 w-5" />
            </div>
            <h3 className="mt-3 text-sm font-semibold text-white">Cleaned Working CSV</h3>
            <p className="mt-1 text-xs text-[#A1A1AA]">
              Download the complete working dataset with all applied cleaning transformations and original headers.
            </p>
          </div>
          <Button
            className="mt-5 w-full"
            variant="secondary"
            disabled={busy !== null}
            onClick={() => void handleDownload('csv', false)}
          >
            <Download className="h-4 w-4" />
            {busy === 'csv-false' ? 'Preparing...' : 'Download Cleaned CSV'}
          </Button>
        </Card>

        <Card className="flex flex-col justify-between p-5">
          <div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#854DFF]/15 text-[#B99CFF]">
              <FileSpreadsheet className="h-5 w-5" />
            </div>
            <h3 className="mt-3 text-sm font-semibold text-white">Filtered CSV</h3>
            <p className="mt-1 text-xs text-[#A1A1AA]">
              Export only the rows matching the filter conditions configured above ({filters.length} active).
            </p>
          </div>
          <Button
            className="mt-5 w-full"
            variant="secondary"
            disabled={busy !== null}
            onClick={() => void handleDownload('csv', true)}
          >
            <Download className="h-4 w-4" />
            {busy === 'csv-true' ? 'Preparing...' : 'Download Filtered CSV'}
          </Button>
        </Card>

        <Card className="flex flex-col justify-between p-5">
          <div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#854DFF]/15 text-[#B99CFF]">
              <FileJson className="h-5 w-5" />
            </div>
            <h3 className="mt-3 text-sm font-semibold text-white">Dataset Summary JSON</h3>
            <p className="mt-1 text-xs text-[#A1A1AA]">
              Machine-readable JSON bundle containing overview, schema, data quality, statistics, and timestamp.
            </p>
          </div>
          <Button
            className="mt-5 w-full"
            variant="secondary"
            disabled={busy !== null}
            onClick={() => void handleDownload('json', true)}
          >
            <Download className="h-4 w-4" />
            {busy === 'json-true' ? 'Generating...' : 'Download Summary JSON'}
          </Button>
        </Card>

        <Card className="flex flex-col justify-between p-5">
          <div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#854DFF]/15 text-[#B99CFF]">
              <FileCode className="h-5 w-5" />
            </div>
            <h3 className="mt-3 text-sm font-semibold text-white">Printable HTML Report</h3>
            <p className="mt-1 text-xs text-[#A1A1AA]">
              Self-contained printable report with overview metrics, quality findings, statistics, filters, and saved charts.
            </p>
          </div>
          <Button
            className="mt-5 w-full"
            variant="primary"
            disabled={busy !== null}
            onClick={() => void handleDownload('html', true)}
          >
            <Printer className="h-4 w-4" />
            {busy === 'html-true' ? 'Building...' : 'Download HTML Report'}
          </Button>
        </Card>

        <Card className="flex flex-col justify-between p-5">
          <div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#854DFF]/15 text-[#B99CFF]">
              <FileText className="h-5 w-5" />
            </div>
            <h3 className="mt-3 text-sm font-semibold text-white">PDF Analytics Report</h3>
            <p className="mt-1 text-xs text-[#A1A1AA]">
              Portable PDF executive report generated locally via fpdf2 with overview, quality, stats, and timestamp.
            </p>
          </div>
          <Button
            className="mt-5 w-full"
            variant="primary"
            disabled={busy !== null}
            onClick={() => void handleDownload('pdf', true)}
          >
            <Download className="h-4 w-4" />
            {busy === 'pdf-true' ? 'Generating PDF...' : 'Download PDF Report'}
          </Button>
        </Card>
      </div>
    </div>
  )
}
