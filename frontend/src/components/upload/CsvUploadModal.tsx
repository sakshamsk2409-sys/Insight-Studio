import React, { useRef, useState } from 'react'
import { AlertCircle, CheckCircle2, FileUp, Sparkles, UploadCloud } from 'lucide-react'
import { uploadDatasetWithProgress } from '../../api/client'
import type { AmbiguousConversion, ColumnType, DatasetUploadResponse } from '../../types'
import { Badge, Button, ErrorBanner, Modal, selectClass } from '../ui/Primitives'

interface CsvUploadModalProps {
  open: boolean
  onClose: () => void
  onUploaded: (resp: DatasetUploadResponse) => void
  samples: string[]
  onLoadSample: (name: string) => Promise<void>
}

export function CsvUploadModal({
  open,
  onClose,
  onUploaded,
  samples,
  onLoadSample,
}: CsvUploadModalProps) {
  const inputRef = useRef<HTMLInputElement | null>(null)
  const [dragging, setDragging] = useState(false)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [progress, setProgress] = useState<number>(0)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
  }

  const handleFile = async (file: File) => {
    setError(null)
    if (!file.name.toLowerCase().endsWith('.csv')) {
      setError('Please select a valid .csv file.')
      return
    }
    setSelectedFile(file)
    setUploading(true)
    setProgress(10)
    try {
      const resp = await uploadDatasetWithProgress(file, (p) => setProgress(p))
      setProgress(100)
      onUploaded(resp)
      setSelectedFile(null)
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to upload CSV file.')
    } finally {
      setUploading(false)
    }
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files?.[0]
    if (file) void handleFile(file)
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Upload CSV Dataset"
      subtitle="UTF-8 CSV files with automatic delimiter detection, schema profiling, and safe working-copy isolation."
    >
      <div className="space-y-5">
        {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click()
          }}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-10 text-center transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#854DFF] ${
            dragging
              ? 'border-[#854DFF] bg-[#854DFF]/10'
              : 'border-[#303036] bg-[#1C1C20]/60 hover:border-[#854DFF]/60 hover:bg-[#1C1C20]'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".csv,text/csv"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0]
              if (f) void handleFile(f)
              e.target.value = ''
            }}
          />
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-[#854DFF]/15 text-[#B99CFF]">
            <UploadCloud className="h-6 w-6" />
          </div>
          <p className="mt-3 text-sm font-medium text-white">
            Drag and drop your CSV file here, or click to browse
          </p>
          <p className="mt-1 text-xs text-[#A1A1AA]">
            Supports comma, semicolon, tab, or pipe delimiters • Up to 50 MB • Original file never mutated
          </p>
        </div>

        {selectedFile && (
          <div className="rounded-xl border border-[#303036] bg-[#1C1C20] p-4">
            <div className="flex items-center justify-between text-xs">
              <div className="flex items-center gap-2 font-medium text-white">
                <FileUp className="h-4 w-4 text-[#B99CFF]" />
                <span>{selectedFile.name}</span>
              </div>
              <span className="text-[#A1A1AA]">{formatSize(selectedFile.size)}</span>
            </div>
            {uploading && (
              <div className="mt-3">
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#080808]">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#854DFF] to-[#B99CFF] transition-all"
                    style={{ width: `${progress}%` }}
                  />
                </div>
                <p className="mt-1.5 text-[11px] text-[#A1A1AA]">Uploading &amp; profiling schema... {progress}%</p>
              </div>
            )}
          </div>
        )}

        {samples.length > 0 && (
          <div className="border-t border-[#303036] pt-4">
            <div className="mb-2 flex items-center gap-2 text-xs font-medium text-[#A1A1AA]">
              <Sparkles className="h-3.5 w-3.5 text-[#B99CFF]" />
              <span>Or start immediately with a built-in sample dataset:</span>
            </div>
            <div className="flex flex-wrap gap-2">
              {samples.map((name) => (
                <Button
                  key={name}
                  size="sm"
                  variant="secondary"
                  disabled={uploading}
                  onClick={async () => {
                    setError(null)
                    setUploading(true)
                    try {
                      await onLoadSample(name)
                      onClose()
                    } catch (err) {
                      setError(err instanceof Error ? err.message : 'Failed to load sample.')
                    } finally {
                      setUploading(false)
                    }
                  }}
                >
                  {name}
                </Button>
              ))}
            </div>
          </div>
        )}
      </div>
    </Modal>
  )
}

export function AmbiguousConversionModal({
  open,
  conversions,
  onConfirm,
  onClose,
}: {
  open: boolean
  conversions: AmbiguousConversion[]
  onConfirm: (
    decisions: Record<string, 'numeric' | 'datetime' | 'categorical' | 'text' | 'boolean' | 'keep'>,
  ) => Promise<void>
  onClose: () => void
}) {
  const [decisions, setDecisions] = useState<Record<string, ColumnType | 'keep'>>(() => {
    const init: Record<string, ColumnType | 'keep'> = {}
    conversions.forEach((c) => {
      init[c.column_id] = c.suggested_type
    })
    return init
  })
  const [saving, setSaving] = useState(false)

  if (!open || conversions.length === 0) return null

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Confirm Ambiguous Column Conversions"
      subtitle="Some columns contain mixed formatting (e.g. currency symbols or partial dates). Choose how Insight Studio should convert them."
    >
      <div className="space-y-4">
        {conversions.map((item) => (
          <div
            key={item.column_id}
            className="rounded-xl border border-[#303036] bg-[#1C1C20] p-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 text-amber-400" />
                <span className="text-sm font-semibold text-white">{item.original_name}</span>
                <Badge tone="warning">{Math.round(item.parseable_ratio * 100)}% parseable</Badge>
              </div>
              <select
                aria-label={`Conversion choice for ${item.original_name}`}
                className={selectClass}
                value={decisions[item.column_id] || item.suggested_type}
                onChange={(e) =>
                  setDecisions((prev) => ({
                    ...prev,
                    [item.column_id]: e.target.value as ColumnType | 'keep',
                  }))
                }
              >
                <option value={item.suggested_type}>Convert to {item.suggested_type} (Recommended)</option>
                <option value="keep">Keep as raw text/categorical</option>
                <option value="text">Force Text</option>
              </select>
            </div>
            <p className="mt-2 text-xs text-[#A1A1AA]">{item.detected_issue}</p>
            {item.sample_problem_values.length > 0 && (
              <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] text-[#A1A1AA]">
                <span>Sample values:</span>
                {item.sample_problem_values.map((v, i) => (
                  <code key={i} className="rounded bg-[#080808] px-1.5 py-0.5 text-[#B99CFF]">
                    {v}
                  </code>
                ))}
              </div>
            )}
          </div>
        ))}

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Decide Later
          </Button>
          <Button
            variant="primary"
            disabled={saving}
            onClick={async () => {
              setSaving(true)
              try {
                await onConfirm(decisions)
              } finally {
                setSaving(false)
              }
            }}
          >
            <CheckCircle2 className="h-4 w-4" />
            {saving ? 'Applying...' : 'Confirm Conversions'}
          </Button>
        </div>
      </div>
    </Modal>
  )
}
