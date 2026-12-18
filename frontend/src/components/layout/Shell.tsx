import React, { useState } from 'react'
import {
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Database,
  FileSpreadsheet,
  FileText,
  Filter,
  LayoutDashboard,
  LayoutGrid,
  Plus,
  ShieldCheck,
  Sigma,
  Sparkles,
  Trash2,
} from 'lucide-react'
import type { DatasetMetadata, NavSection } from '../../types'
import { Badge, Button, selectClass } from '../ui/Primitives'

const NAV_ITEMS: Array<{ id: NavSection; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: 'overview', label: 'Overview', icon: LayoutGrid },
  { id: 'explorer', label: 'Dataset Explorer', icon: Database },
  { id: 'quality', label: 'Data Quality', icon: ShieldCheck },
  { id: 'statistics', label: 'Statistics', icon: Sigma },
  { id: 'visualizations', label: 'Visualizations', icon: BarChart3 },
  { id: 'query', label: 'Query Builder', icon: Filter },
  { id: 'dashboards', label: 'Saved Dashboards', icon: LayoutDashboard },
  { id: 'reports', label: 'Reports', icon: FileText },
]

interface ShellProps {
  activeSection: NavSection
  onNavigate: (section: NavSection) => void
  datasets: DatasetMetadata[]
  activeDatasetId: string | null
  onSelectDataset: (id: string) => void
  onOpenUpload: () => void
  onDeleteDataset: (id: string) => void
  samples: string[]
  onLoadSample: (sampleName: string) => void
  children: React.ReactNode
}

export function Shell({
  activeSection,
  onNavigate,
  datasets,
  activeDatasetId,
  onSelectDataset,
  onOpenUpload,
  onDeleteDataset,
  samples,
  onLoadSample,
  children,
}: ShellProps) {
  const [collapsed, setCollapsed] = useState(false)
  const activeDs = datasets.find((d) => d.id === activeDatasetId) || null

  return (
    <div className="flex min-h-screen bg-[#080808] text-white">
      {/* Collapsible Left Sidebar */}
      <aside
        aria-label="Primary Navigation"
        className={`sticky top-0 flex h-screen flex-col border-r border-[#303036] bg-[#141414] transition-all duration-200 ${
          collapsed ? 'w-[72px]' : 'w-64'
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-[#303036] px-4">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-[#854DFF] to-[#5B21B6] shadow-glow-sm">
              <Sparkles className="h-4 w-4 text-white" />
            </div>
            {!collapsed && (
              <div className="truncate">
                <span className="text-sm font-semibold tracking-tight text-white">Insight Studio</span>
                <p className="text-[10px] text-[#A1A1AA]">Local Analytics</p>
              </div>
            )}
          </div>
          <button
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="rounded-lg p-1.5 text-[#A1A1AA] hover:bg-[#1C1C20] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#854DFF]"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const isActive = activeSection === item.id
            return (
              <button
                key={item.id}
                onClick={() => onNavigate(item.id)}
                title={collapsed ? item.label : undefined}
                aria-current={isActive ? 'page' : undefined}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#854DFF] ${
                  isActive
                    ? 'border border-[#854DFF]/40 bg-[#854DFF]/15 text-white shadow-glow-sm'
                    : 'border border-transparent text-[#A1A1AA] hover:bg-[#1C1C20] hover:text-white'
                }`}
              >
                <Icon className={`h-4 w-4 shrink-0 ${isActive ? 'text-[#B99CFF]' : ''}`} />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </button>
            )
          })}
        </nav>

        <div className="border-t border-[#303036] p-3">
          <Button
            variant="primary"
            size="sm"
            onClick={onOpenUpload}
            className="w-full"
            title="Upload CSV dataset"
          >
            <Plus className="h-4 w-4 shrink-0" />
            {!collapsed && <span>Upload CSV</span>}
          </Button>
        </div>
      </aside>

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Navigation Bar */}
        <header className="sticky top-0 z-20 flex h-16 flex-wrap items-center justify-between gap-3 border-b border-[#303036] bg-[#080808]/90 px-6 backdrop-blur-md">
          <div className="flex items-center gap-3">
            <h1 className="text-sm font-semibold text-white">
              {NAV_ITEMS.find((i) => i.id === activeSection)?.label}
            </h1>
            {activeDs && (
              <div className="hidden items-center gap-2 sm:flex">
                <Badge tone="purple">
                  {activeDs.row_count.toLocaleString()} rows × {activeDs.column_count} cols
                </Badge>
                {activeDs.operation_count > 0 && (
                  <Badge tone="success">{activeDs.operation_count} cleaning step(s)</Badge>
                )}
                {activeDs.has_pending_confirmations && (
                  <Badge tone="warning">Pending type confirmation</Badge>
                )}
              </div>
            )}
          </div>

          <div className="flex items-center gap-2.5">
            {samples.length > 0 && (
              <select
                aria-label="Load sample dataset"
                className={`${selectClass} hidden py-1.5 text-xs md:block`}
                value=""
                onChange={(e) => {
                  if (e.target.value) onLoadSample(e.target.value)
                }}
              >
                <option value="">Try sample CSV...</option>
                {samples.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            )}

            {datasets.length > 0 && (
              <div className="flex items-center gap-1.5">
                <FileSpreadsheet className="hidden h-4 w-4 text-[#B99CFF] sm:block" />
                <select
                  aria-label="Active dataset"
                  className={`${selectClass} max-w-[210px] py-1.5 text-xs`}
                  value={activeDatasetId || ''}
                  onChange={(e) => onSelectDataset(e.target.value)}
                >
                  {datasets.map((ds) => (
                    <option key={ds.id} value={ds.id}>
                      {ds.name} ({ds.row_count} rows)
                    </option>
                  ))}
                </select>
                {activeDs && (
                  <button
                    onClick={() => onDeleteDataset(activeDs.id)}
                    title="Delete active dataset"
                    aria-label="Delete active dataset"
                    className="rounded-lg border border-[#303036] bg-[#1C1C20] p-1.5 text-[#A1A1AA] hover:border-red-500/50 hover:text-red-300"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-6">{children}</main>
      </div>
    </div>
  )
}
