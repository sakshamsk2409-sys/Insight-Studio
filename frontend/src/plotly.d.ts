declare module 'plotly.js-dist-min' {
  import type { Config, Data, Layout } from 'plotly.js'
  const PlotlyDist: {
    react: (root: HTMLElement, data: Data[], layout?: Partial<Layout>, config?: Partial<Config>) => Promise<HTMLElement>
    purge: (root: HTMLElement) => void
    Plots: {
      resize: (root: HTMLElement) => void
    }
    downloadImage: (
      root: HTMLElement,
      opts: { format: 'png' | 'svg' | 'jpeg' | 'webp'; width: number; height: number; filename: string },
    ) => Promise<string>
  }
  export default PlotlyDist
}
