import { useEffect, useState } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronLeft, ChevronRight, Search } from 'lucide-react'
import { api } from '../../api/client'
import type { DatasetPreviewResponse } from '../../types'
import {
  Button,
  Card,
  ErrorBanner,
  LoadingState,
  TypeBadge,
  inputClass,
  selectClass,
} from '../ui/Primitives'

export function ExplorerView({
  datasetId,
  refreshKey,
}: {
  datasetId: string
  refreshKey: string
}) {
  const [data, setData] = useState<DatasetPreviewResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)
  const [mode, setMode] = useState<'page' | 'head' | 'tail'>('page')
  const [searchInput, setSearchInput] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState<string>('')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc')

  useEffect(() => {
    const timer = setTimeout(() => {
      setPage(1)
      setSearchQuery(searchInput)
    }, 250)
    return () => clearTimeout(timer)
  }, [searchInput])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    api
      .getPreview(datasetId, {
        page,
        pageSize,
        mode,
        search: searchQuery || undefined,
        sortBy: sortBy || undefined,
        sortDir,
      })
      .then((res) => {
        if (!cancelled) setData(res)
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load table rows.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [datasetId, refreshKey, page, pageSize, mode, searchQuery, sortBy, sortDir])

  const toggleSort = (colId: string) => {
    if (sortBy === colId) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortBy(colId)
      setSortDir('asc')
    }
    setPage(1)
  }

  return (
    <div className="space-y-4">
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="relative min-w-[240px] flex-1 max-w-md">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#71717A]" />
            <input
              type="search"
              aria-label="Search rows"
              placeholder="Search across all columns..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className={`${inputClass} w-full pl-9`}
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="flex rounded-lg border border-[#303036] bg-[#1C1C20] p-0.5 text-xs">
              {(['page', 'head', 'tail'] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => {
                    setMode(m)
                    setPage(1)
                  }}
                  className={`rounded-md px-3 py-1.5 font-medium capitalize transition-colors ${
                    mode === m ? 'bg-[#854DFF] text-white' : 'text-[#A1A1AA] hover:text-white'
                  }`}
                >
                  {m === 'page' ? 'Paginated' : m === 'head' ? 'First Rows' : 'Last Rows'}
                </button>
              ))}
            </div>

            <select
              aria-label="Rows per page"
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value))
                setPage(1)
              }}
              className={`${selectClass} py-1.5 text-xs`}
            >
              <option value={15}>15 rows</option>
              <option value={25}>25 rows</option>
              <option value={50}>50 rows</option>
              <option value={100}>100 rows</option>
            </select>
          </div>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {loading && !data ? (
        <LoadingState message="Loading dataset rows..." />
      ) : data ? (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#303036] bg-[#1C1C20]/80 text-[#A1A1AA]">
                <tr>
                  <th className="w-12 px-3 py-3 text-center text-[#71717A]">#</th>
                  {data.columns.map((col) => (
                    <th key={col.internal_id} className="whitespace-nowrap px-4 py-3">
                      <button
                        onClick={() => toggleSort(col.internal_id)}
                        className="group flex items-center gap-1.5 font-semibold text-white hover:text-[#B99CFF]"
                      >
                        <span>{col.original_name}</span>
                        <TypeBadge type={col.effective_type} />
                        {sortBy === col.internal_id ? (
                          sortDir === 'asc' ? (
                            <ArrowUp className="h-3.5 w-3.5 text-[#854DFF]" />
                          ) : (
                            <ArrowDown className="h-3.5 w-3.5 text-[#854DFF]" />
                          )
                        ) : (
                          <ArrowUpDown className="h-3 w-3 opacity-40 group-hover:opacity-100" />
                        )}
                      </button>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#303036]">
                {data.rows.length === 0 ? (
                  <tr>
                    <td colSpan={data.columns.length + 1} className="px-6 py-12 text-center text-sm text-[#A1A1AA]">
                      No rows match your search criteria.
                    </td>
                  </tr>
                ) : (
                  data.rows.map((row, idx) => (
                    <tr key={idx} className="hover:bg-[#1C1C20]/50">
                      <td className="px-3 py-2.5 text-center text-[#71717A]">
                        {mode === 'page' ? (data.page - 1) * data.page_size + idx + 1 : idx + 1}
                      </td>
                      {data.columns.map((col) => {
                        const val = row[col.internal_id]
                        return (
                          <td key={col.internal_id} className="max-w-[260px] truncate px-4 py-2.5 text-white">
                            {val === null || val === undefined || val === '' ? (
                              <span className="rounded bg-[#1C1C20] px-1.5 py-0.5 text-[11px] italic text-[#71717A]">
                                missing
                              </span>
                            ) : (
                              String(val)
                            )}
                          </td>
                        )
                      })}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#303036] px-4 py-3 text-xs text-[#A1A1AA]">
            <span>
              Showing {data.rows.length} of {data.total_rows.toLocaleString()} matching row(s)
              {mode === 'page' && ` • Page ${data.page} of ${data.total_pages}`}
            </span>
            {mode === 'page' && (
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={data.page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                  Prev
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={data.page >= data.total_pages}
                  onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                >
                  Next
                  <ChevronRight className="h-3.5 w-3.5" />
                </Button>
              </div>
            )}
          </div>
        </Card>
      ) : null}
    </div>
  )
}
