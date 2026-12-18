import { useEffect, useRef } from 'react'
import Plotly from 'plotly.js-dist-min'
import type { Config, Data, Layout } from 'plotly.js'
import { Download } from 'lucide-react'
import { Button } from './Primitives'

interface PlotlyChartProps {
  data: Array<Record<string, unknown>>
  layout: Record<string, unknown>
  height?: number
  exportName?: string
  showExport?: boolean
}

export function PlotlyChart({
  data,
  layout,
  height = 380,
  exportName = 'insight-chart',
  showExport = true,
}: PlotlyChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return

    const mergedLayout = {
      ...layout,
      height,
      autosize: true,
    }
    const config: Partial<Config> = {
      responsive: true,
      displaylogo: false,
      modeBarButtonsToRemove: ['lasso2d', 'select2d'],
    }

    void Plotly.react(el, data as Data[], mergedLayout as Partial<Layout>, config)

    const ro = new ResizeObserver(() => {
      if (containerRef.current) {
        Plotly.Plots.resize(containerRef.current)
      }
    })
    ro.observe(el)

    return () => {
      ro.disconnect()
      if (containerRef.current) {
        Plotly.purge(containerRef.current)
      }
    }
  }, [data, layout, height])

  const handleExportPng = async () => {
    if (!containerRef.current) return
    await Plotly.downloadImage(containerRef.current, {
      format: 'png',
      width: 1200,
      height: 700,
      filename: exportName,
    })
  }

  return (
    <div className="relative w-full">
      {showExport && (
        <div className="mb-2 flex justify-end">
          <Button size="sm" variant="ghost" onClick={handleExportPng} title="Export chart as PNG">
            <Download className="h-3.5 w-3.5" />
            Export PNG
          </Button>
        </div>
      )}
      <div ref={containerRef} className="w-full" style={{ minHeight: height }} />
    </div>
  )
}
