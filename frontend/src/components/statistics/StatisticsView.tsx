import { useEffect, useState } from 'react'
import { Info, Play, TrendingUp } from 'lucide-react'
import { api } from '../../api/client'
import type {
  ColumnSchema,
  CorrelationMatrix,
  CrosstabResponse,
  RegressionResponse,
  StatisticsSummaryResponse,
} from '../../types'
import {
  Badge,
  Button,
  Card,
  CardHeader,
  ErrorBanner,
  LoadingState,
  selectClass,
} from '../ui/Primitives'

export function StatisticsView({
  datasetId,
  columns,
  refreshKey,
}: {
  datasetId: string
  columns: ColumnSchema[]
  refreshKey: string
}) {
  const [stats, setStats] = useState<StatisticsSummaryResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [matrixMode, setMatrixMode] = useState<'pearson' | 'spearman' | 'covariance'>('pearson')

  const catCols = columns.filter((c) => c.effective_type === 'categorical' || c.effective_type === 'boolean')
  const numCols = columns.filter((c) => c.effective_type === 'numeric')

  const [rowCol, setRowCol] = useState('')
  const [colCol, setColCol] = useState('')
  const [crosstab, setCrosstab] = useState<CrosstabResponse | null>(null)

  const [regX, setRegX] = useState('')
  const [regY, setRegY] = useState('')
  const [regression, setRegression] = useState<RegressionResponse | null>(null)

  useEffect(() => {
    setRowCol(catCols[0]?.internal_id || '')
    setColCol(catCols[1]?.internal_id || '')
    setRegX(numCols[0]?.internal_id || '')
    setRegY(numCols[1]?.internal_id || '')
    setCrosstab(null)
    setRegression(null)
  }, [datasetId, columns.length])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    api
      .getStatistics(datasetId)
      .then((res) => {
        if (!cancelled) setStats(res)
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to compute statistics.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [datasetId, refreshKey])

  const activeMatrix: CorrelationMatrix | null =
    !stats
      ? null
      : matrixMode === 'pearson'
        ? stats.pearson_correlation
        : matrixMode === 'spearman'
          ? stats.spearman_correlation
          : stats.covariance

  const runCrosstab = async () => {
    if (!rowCol || !colCol) return
    setError(null)
    try {
      const res = await api.runCrosstab(datasetId, rowCol, colCol)
      setCrosstab(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Crosstab failed.')
    }
  }

  const runRegression = async () => {
    if (!regX || !regY) return
    setError(null)
    try {
      const res = await api.runRegression(datasetId, regX, regY)
      setRegression(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Regression failed.')
    }
  }

  if (loading && !stats) return <LoadingState message="Calculating descriptive and inferential statistics..." />
  if (!stats) return error ? <ErrorBanner message={error} /> : null

  return (
    <div className="space-y-6">
      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {/* Descriptive Statistics */}
      <Card>
        <CardHeader
          title="Descriptive Statistics"
          subtitle="Distribution center, spread, quartiles, skewness, and kurtosis across numeric columns"
        />
        {stats.descriptive.length === 0 ? (
          <p className="p-5 text-xs text-[#A1A1AA]">No numeric columns found in this dataset.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#303036] bg-[#1C1C20]/70 text-[#A1A1AA]">
                <tr>
                  <th className="px-3 py-3">Column</th>
                  <th className="px-3 py-3">Count</th>
                  <th className="px-3 py-3">Mean</th>
                  <th className="px-3 py-3">Median</th>
                  <th className="px-3 py-3">Mode</th>
                  <th className="px-3 py-3">Min / Max</th>
                  <th className="px-3 py-3">Range</th>
                  <th className="px-3 py-3">Std Dev</th>
                  <th className="px-3 py-3">IQR (Q25–Q75)</th>
                  <th className="px-3 py-3">Skew / Kurt</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#303036]">
                {stats.descriptive.map((d) => (
                  <tr key={d.column_id} className="hover:bg-[#1C1C20]/40">
                    <td className="px-3 py-3 font-medium text-white">
                      {d.original_name}
                      {d.note && <div className="text-[10px] font-normal text-amber-300">{d.note}</div>}
                    </td>
                    <td className="px-3 py-3 text-[#A1A1AA]">{d.count}</td>
                    <td className="px-3 py-3 text-white">{d.mean ?? '—'}</td>
                    <td className="px-3 py-3 text-[#B99CFF]">{d.median ?? '—'}</td>
                    <td className="px-3 py-3 text-[#A1A1AA]">{d.mode !== null && d.mode !== undefined ? String(d.mode) : '—'}</td>
                    <td className="px-3 py-3 text-[#A1A1AA]">
                      {d.min ?? '—'} / {d.max ?? '—'}
                    </td>
                    <td className="px-3 py-3 text-[#A1A1AA]">{d.range ?? '—'}</td>
                    <td className="px-3 py-3 text-[#A1A1AA]">{d.std ?? '—'}</td>
                    <td className="px-3 py-3 text-[#A1A1AA]">
                      {d.iqr ?? '—'} ({d.q25 ?? '—'}–{d.q75 ?? '—'})
                    </td>
                    <td className="px-3 py-3 text-[#A1A1AA]">
                      {d.skewness ?? '—'} / {d.kurtosis ?? '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Correlation & Covariance */}
      <Card>
        <CardHeader
          title="Relationships: Correlation & Covariance"
          subtitle="Measure how strongly pairs of numeric columns move together"
          action={
            <div className="flex rounded-lg border border-[#303036] bg-[#1C1C20] p-0.5 text-xs">
              {(['pearson', 'spearman', 'covariance'] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => setMatrixMode(m)}
                  className={`rounded-md px-3 py-1.5 font-medium capitalize ${
                    matrixMode === m ? 'bg-[#854DFF] text-white' : 'text-[#A1A1AA] hover:text-white'
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          }
        />
        <div className="space-y-4 p-5">
          {!activeMatrix ? (
            <p className="text-xs text-[#A1A1AA]">
              At least two non-constant numeric columns are required to compute correlation and covariance matrices.
            </p>
          ) : (
            <>
              <div className="flex items-start gap-2.5 rounded-lg border border-[#854DFF]/35 bg-[#854DFF]/10 px-4 py-3 text-xs text-[#B99CFF]">
                <Info className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{activeMatrix.causation_note}</span>
              </div>

              {activeMatrix.top_pairs.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {activeMatrix.top_pairs.slice(0, 4).map((p, i) => (
                    <Badge key={i} tone={Math.abs(p.value) >= 0.6 ? 'purple' : 'neutral'}>
                      {p.label_a} ↔ {p.label_b}: {p.summary}
                    </Badge>
                  ))}
                </div>
              )}

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-[#303036] text-[#A1A1AA]">
                    <tr>
                      <th className="px-3 py-2">Variable</th>
                      {activeMatrix.columns.map((c) => (
                        <th key={c} className="whitespace-nowrap px-3 py-2">
                          {activeMatrix.labels[c]}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#303036]">
                    {activeMatrix.columns.map((rowId, rIdx) => (
                      <tr key={rowId}>
                        <td className="whitespace-nowrap px-3 py-2 font-medium text-white">
                          {activeMatrix.labels[rowId]}
                        </td>
                        {activeMatrix.matrix[rIdx].map((val, cIdx) => {
                          const strong =
                            matrixMode !== 'covariance' && val !== null && Math.abs(val) >= 0.6 && rIdx !== cIdx
                          return (
                            <td
                              key={cIdx}
                              className={`px-3 py-2 ${strong ? 'font-semibold text-[#B99CFF]' : 'text-[#A1A1AA]'}`}
                            >
                              {val ?? '—'}
                            </td>
                          )
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      </Card>

      {/* Crosstab & Linear Regression */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Categorical Crosstab" subtitle="Compare frequency counts across two categories" />
          <div className="space-y-4 p-5">
            {catCols.length < 2 ? (
              <p className="text-xs text-[#A1A1AA]">Requires at least 2 categorical or boolean columns.</p>
            ) : (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <select value={rowCol} onChange={(e) => setRowCol(e.target.value)} className={selectClass}>
                    {catCols.map((c) => (
                      <option key={c.internal_id} value={c.internal_id}>
                        Rows: {c.original_name}
                      </option>
                    ))}
                  </select>
                  <select value={colCol} onChange={(e) => setColCol(e.target.value)} className={selectClass}>
                    {catCols.map((c) => (
                      <option key={c.internal_id} value={c.internal_id}>
                        Cols: {c.original_name}
                      </option>
                    ))}
                  </select>
                  <Button size="sm" variant="primary" onClick={() => void runCrosstab()}>
                    <Play className="h-3.5 w-3.5" />
                    Compute
                  </Button>
                </div>

                {crosstab && (
                  <div className="overflow-x-auto rounded-lg border border-[#303036]">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-[#303036] bg-[#1C1C20] text-[#A1A1AA]">
                        <tr>
                          <th className="px-3 py-2">{crosstab.row_label} \ {crosstab.col_label}</th>
                          {crosstab.col_values.map((cv) => (
                            <th key={cv} className="px-3 py-2">{cv}</th>
                          ))}
                          <th className="px-3 py-2 text-[#B99CFF]">Total</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#303036]">
                        {crosstab.row_values.map((rv, rIdx) => (
                          <tr key={rv}>
                            <td className="px-3 py-2 font-medium text-white">{rv}</td>
                            {crosstab.counts[rIdx].map((cnt, cIdx) => (
                              <td key={cIdx} className="px-3 py-2 text-[#A1A1AA]">{cnt}</td>
                            ))}
                            <td className="px-3 py-2 font-semibold text-[#B99CFF]">{crosstab.row_totals[rIdx]}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Linear Regression Explorer" subtitle="Fit a simple trend line between two numeric columns" />
          <div className="space-y-4 p-5">
            {numCols.length < 2 ? (
              <p className="text-xs text-[#A1A1AA]">Requires at least 2 numeric columns.</p>
            ) : (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <select value={regX} onChange={(e) => setRegX(e.target.value)} className={selectClass}>
                    {numCols.map((c) => (
                      <option key={c.internal_id} value={c.internal_id}>
                        Predictor (X): {c.original_name}
                      </option>
                    ))}
                  </select>
                  <select value={regY} onChange={(e) => setRegY(e.target.value)} className={selectClass}>
                    {numCols.map((c) => (
                      <option key={c.internal_id} value={c.internal_id}>
                        Outcome (Y): {c.original_name}
                      </option>
                    ))}
                  </select>
                  <Button size="sm" variant="primary" onClick={() => void runRegression()}>
                    <TrendingUp className="h-3.5 w-3.5" />
                    Fit Line
                  </Button>
                </div>

                {regression && (
                  <div className="space-y-3 rounded-xl border border-[#303036] bg-[#1C1C20] p-4 text-xs">
                    <div className="flex flex-wrap gap-2">
                      <Badge tone="purple">R² = {regression.r_squared ?? '—'}</Badge>
                      <Badge tone="neutral">Slope = {regression.slope ?? '—'}</Badge>
                      <Badge tone="neutral">Intercept = {regression.intercept ?? '—'}</Badge>
                      <Badge tone="neutral">p-value = {regression.p_value ?? '—'}</Badge>
                    </div>
                    <p className="text-sm text-white">{regression.interpretation}</p>
                    {regression.warnings.map((w, i) => (
                      <p key={i} className="text-amber-300">Note: {w}</p>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>
        </Card>
      </div>

      {/* Outliers & 95% Confidence Intervals */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Outlier Detection (IQR & Z-Score)" subtitle="Identify extreme values using distribution bounds" />
          <div className="divide-y divide-[#303036]">
            {stats.outliers.map((o) => (
              <div key={o.column_id} className="p-4 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{o.original_name}</span>
                  <div className="flex gap-1.5">
                    <Badge tone={o.iqr_outlier_count > 0 ? 'warning' : 'success'}>
                      IQR Outliers: {o.iqr_outlier_count}
                    </Badge>
                    {o.zscore_applicable && (
                      <Badge tone="neutral">Z &gt; 3: {o.zscore_outlier_count}</Badge>
                    )}
                  </div>
                </div>
                <p className="mt-1 text-[#A1A1AA]">
                  Normal IQR range: [{o.iqr_lower_bound ?? '—'} to {o.iqr_upper_bound ?? '—'}] • {o.zscore_note}
                </p>
                {o.sample_outliers.length > 0 && (
                  <p className="mt-1 text-[#B99CFF]">Sample extreme values: {o.sample_outliers.join(', ')}</p>
                )}
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <CardHeader title="95% Confidence Intervals for the Mean" subtitle="Estimated range for the true population average" />
          <div className="divide-y divide-[#303036]">
            {stats.confidence_intervals.map((ci) => (
              <div key={ci.column_id} className="p-4 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{ci.original_name} (n={ci.n})</span>
                  {ci.applicable ? (
                    <Badge tone="purple">
                      {ci.mean} ± {ci.margin_of_error} [{ci.ci_95_low}, {ci.ci_95_high}]
                    </Badge>
                  ) : (
                    <Badge tone="neutral">Unavailable</Badge>
                  )}
                </div>
                <p className="mt-1 text-[#A1A1AA]">{ci.assumptions}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}
