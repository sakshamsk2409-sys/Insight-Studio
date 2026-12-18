import { useCallback, useEffect, useState } from 'react'
import { FileSpreadsheet, Sparkles, UploadCloud } from 'lucide-react'
import { api } from './api/client'
import { DashboardsView } from './components/dashboards/DashboardsView'
import { ExplorerView } from './components/explorer/ExplorerView'
import { Shell } from './components/layout/Shell'
import { OverviewView } from './components/overview/OverviewView'
import { QualityView } from './components/quality/QualityView'
import { QueryBuilderView } from './components/query/QueryBuilderView'
import { ReportsView } from './components/reports/ReportsView'
import { StatisticsView } from './components/statistics/StatisticsView'
import { Button, EmptyState, ErrorBanner, LoadingState } from './components/ui/Primitives'
import { AmbiguousConversionModal, CsvUploadModal } from './components/upload/CsvUploadModal'
import { VisualizationsView } from './components/visualizations/VisualizationsView'
import type {
  DashboardRecord,
  DatasetDetailResponse,
  DatasetMetadata,
  DatasetUploadResponse,
  NavSection,
} from './types'

export function App() {
  const [section, setSection] = useState<NavSection>('overview')
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([])
  const [activeDatasetId, setActiveDatasetId] = useState<string | null>(null)
  const [detail, setDetail] = useState<DatasetDetailResponse | null>(null)
  const [dashboards, setDashboards] = useState<DashboardRecord[]>([])
  const [samples, setSamples] = useState<string[]>([])

  const [loadingInit, setLoadingInit] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [uploadWarnings, setUploadWarnings] = useState<string[]>([])
  const [uploadOpen, setUploadOpen] = useState(false)
  const [confirmOpen, setConfirmOpen] = useState(false)

  const refreshDatasetsAndDashboards = useCallback(async (preferId?: string) => {
    const [dsList, dashList] = await Promise.all([api.listDatasets(), api.listDashboards()])
    setDatasets(dsList)
    setDashboards(dashList)
    const nextId = preferId && dsList.some((d) => d.id === preferId)
      ? preferId
      : dsList[0]?.id || null
    setActiveDatasetId((prev) => {
      if (preferId) return nextId
      if (prev && dsList.some((d) => d.id === prev)) return prev
      return nextId
    })
  }, [])

  useEffect(() => {
    let cancelled = false
    Promise.all([api.listDatasets(), api.listDashboards(), api.listSamples()])
      .then(([dsList, dashList, sampleList]) => {
        if (cancelled) return
        setDatasets(dsList)
        setDashboards(dashList)
        setSamples(sampleList)
        if (dsList.length > 0) setActiveDatasetId(dsList[0].id)
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Unable to connect to Insight Studio backend.')
      })
      .finally(() => {
        if (!cancelled) setLoadingInit(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const loadDetail = useCallback(async (dsId: string) => {
    setError(null)
    try {
      const d = await api.getDataset(dsId)
      setDetail(d)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dataset schema.')
    }
  }, [])

  useEffect(() => {
    if (activeDatasetId) {
      void loadDetail(activeDatasetId)
    } else {
      setDetail(null)
    }
  }, [activeDatasetId, loadDetail])

  const handleUploaded = async (resp: DatasetUploadResponse) => {
    setUploadWarnings(resp.warnings || [])
    await refreshDatasetsAndDashboards(resp.dataset.id)
    setDetail({
      dataset: resp.dataset,
      columns: resp.columns,
      ambiguous_conversions: resp.ambiguous_conversions,
    })
    setSection('overview')
    if (resp.ambiguous_conversions.length > 0) {
      setConfirmOpen(true)
    }
  }

  const handleLoadSample = async (sampleName: string) => {
    setError(null)
    try {
      const resp = await api.loadSample(sampleName)
      await handleUploaded(resp)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sample CSV.')
    }
  }

  const handleDeleteDataset = async (id: string) => {
    setError(null)
    try {
      await api.deleteDataset(id)
      await refreshDatasetsAndDashboards()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete dataset.')
    }
  }

  const handleDatasetMutated = async () => {
    if (!activeDatasetId) return
    await Promise.all([refreshDatasetsAndDashboards(activeDatasetId), loadDetail(activeDatasetId)])
  }

  const renderMain = () => {
    if (loadingInit) {
      return <LoadingState message="Initializing Insight Studio..." />
    }

    if (!activeDatasetId || !detail) {
      return (
        <div className="mx-auto max-w-3xl py-10">
          <EmptyState
            icon={<Sparkles className="h-6 w-6" />}
            title="Welcome to Insight Studio"
            description="Upload any CSV file to automatically inspect columns, uncover data quality issues, run visual queries, explore statistics, and build interactive dashboards — completely locally."
            action={
              <div className="flex flex-wrap justify-center gap-3">
                <Button variant="primary" onClick={() => setUploadOpen(true)}>
                  <UploadCloud className="h-4 w-4" />
                  Upload CSV File
                </Button>
                {samples.includes('retail_sales.csv') && (
                  <Button variant="secondary" onClick={() => void handleLoadSample('retail_sales.csv')}>
                    <FileSpreadsheet className="h-4 w-4" />
                    Try Retail Sales Sample
                  </Button>
                )}
              </div>
            }
          />
        </div>
      )
    }

    const refreshKey = `${detail.dataset.updated_at}-${detail.dataset.operation_count}`

    switch (section) {
      case 'overview':
        return (
          <OverviewView
            datasetId={activeDatasetId}
            detail={detail}
            onDetailUpdated={(upd) => {
              setDetail(upd)
              void refreshDatasetsAndDashboards(activeDatasetId)
            }}
            onOpenConfirmConversions={() => setConfirmOpen(true)}
          />
        )
      case 'explorer':
        return <ExplorerView datasetId={activeDatasetId} refreshKey={refreshKey} />
      case 'quality':
        return (
          <QualityView
            datasetId={activeDatasetId}
            columns={detail.columns}
            refreshKey={refreshKey}
            onDatasetMutated={() => void handleDatasetMutated()}
          />
        )
      case 'statistics':
        return (
          <StatisticsView
            datasetId={activeDatasetId}
            columns={detail.columns}
            refreshKey={refreshKey}
          />
        )
      case 'visualizations':
        return (
          <VisualizationsView
            datasetId={activeDatasetId}
            columns={detail.columns}
            refreshKey={refreshKey}
            dashboards={dashboards}
            onDashboardSaved={() => void refreshDatasetsAndDashboards(activeDatasetId)}
          />
        )
      case 'query':
        return (
          <QueryBuilderView
            datasetId={activeDatasetId}
            datasetName={detail.dataset.name}
            columns={detail.columns}
          />
        )
      case 'dashboards':
        return (
          <DashboardsView
            dashboards={dashboards}
            activeDatasetId={activeDatasetId}
            columns={detail.columns}
            onDashboardsChanged={() => void refreshDatasetsAndDashboards(activeDatasetId)}
            onSelectDataset={(id) => setActiveDatasetId(id)}
          />
        )
      case 'reports':
        return (
          <ReportsView
            datasetId={activeDatasetId}
            datasetName={detail.dataset.name}
            columns={detail.columns}
            dashboards={dashboards}
          />
        )
    }
  }

  return (
    <>
      <Shell
        activeSection={section}
        onNavigate={setSection}
        datasets={datasets}
        activeDatasetId={activeDatasetId}
        onSelectDataset={setActiveDatasetId}
        onOpenUpload={() => setUploadOpen(true)}
        onDeleteDataset={(id) => void handleDeleteDataset(id)}
        samples={samples}
        onLoadSample={(name) => void handleLoadSample(name)}
      >
        <div className="space-y-4">
          {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}
          {uploadWarnings.length > 0 && (
            <div className="flex items-center justify-between rounded-xl border border-amber-500/40 bg-amber-950/25 px-4 py-2.5 text-xs text-amber-200">
              <span>{uploadWarnings.join(' ')}</span>
              <button onClick={() => setUploadWarnings([])} className="underline">
                Dismiss
              </button>
            </div>
          )}
          {renderMain()}
        </div>
      </Shell>

      <CsvUploadModal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={(resp) => void handleUploaded(resp)}
        samples={samples}
        onLoadSample={handleLoadSample}
      />

      {detail && (
        <AmbiguousConversionModal
          open={confirmOpen}
          conversions={detail.ambiguous_conversions}
          onClose={() => setConfirmOpen(false)}
          onConfirm={async (decisions) => {
            const updated = await api.confirmConversions(detail.dataset.id, decisions)
            setDetail(updated)
            setConfirmOpen(false)
            await refreshDatasetsAndDashboards(detail.dataset.id)
          }}
        />
      )}
    </>
  )
}

export default App
