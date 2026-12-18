import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'

vi.mock('plotly.js-dist-min', () => ({
  default: {
    react: vi.fn(),
    purge: vi.fn(),
    Plots: { resize: vi.fn() },
    downloadImage: vi.fn(),
  },
}))

const mockOverview = {
  dataset_id: 'ds-1',
  name: 'retail sales',
  row_count: 120,
  column_count: 3,
  total_missing_cells: 2,
  missing_cells_pct: 0.56,
  duplicate_rows: 0,
  numeric_columns: 1,
  categorical_columns: 1,
  date_columns: 1,
  boolean_columns: 0,
  text_columns: 0,
  memory_usage_bytes: 12400,
  memory_usage_human: '12.1 KB',
  numeric_summary: [
    { column_id: 'c2_revenue', column: 'Revenue', count: 120, mean: 2400, median: 2100, std: 900, min: 150, max: 6500 },
  ],
  categorical_summary: [
    { column_id: 'c1_region', column: 'Region', count: 120, unique: 4, top_value: 'Europe', top_frequency: 36 },
  ],
}

const mockDatasetDetail = {
  dataset: {
    id: 'ds-1',
    name: 'retail sales',
    filename: 'retail_sales.csv',
    file_size_bytes: 8200,
    delimiter: ',',
    encoding: 'utf-8',
    row_count: 120,
    column_count: 3,
    created_at: '2026-12-18T10:00:00Z',
    updated_at: '2026-12-18T10:00:00Z',
    has_pending_confirmations: false,
    operation_count: 0,
  },
  columns: [
    {
      original_name: 'Order Date',
      internal_id: 'c0_order_date',
      inferred_type: 'datetime',
      effective_type: 'datetime',
      pandas_dtype: 'datetime64[ns]',
      possible_identifier: false,
      missing_count: 0,
      missing_pct: 0,
      unique_count: 90,
      example_values: ['2025-01-04'],
      min_value: '2025-01-04',
      max_value: '2025-12-28',
      mean_value: null,
      median_value: null,
      std_value: null,
      mixed_type_warning: null,
    },
    {
      original_name: 'Region',
      internal_id: 'c1_region',
      inferred_type: 'categorical',
      effective_type: 'categorical',
      pandas_dtype: 'str',
      possible_identifier: false,
      missing_count: 0,
      missing_pct: 0,
      unique_count: 4,
      example_values: ['Europe', 'North America'],
      min_value: null,
      max_value: null,
      mean_value: null,
      median_value: null,
      std_value: null,
      mixed_type_warning: null,
    },
    {
      original_name: 'Revenue',
      internal_id: 'c2_revenue',
      inferred_type: 'numeric',
      effective_type: 'numeric',
      pandas_dtype: 'float64',
      possible_identifier: false,
      missing_count: 2,
      missing_pct: 1.67,
      unique_count: 118,
      example_values: [1250.5, 4300.0],
      min_value: 150,
      max_value: 6500,
      mean_value: 2400,
      median_value: 2100,
      std_value: 900,
      mixed_type_warning: null,
    },
  ],
  ambiguous_conversions: [],
}

describe('Insight Studio UI', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input)
        if (url === '/api/datasets') {
          return new Response(JSON.stringify([mockDatasetDetail.dataset]), { status: 200 })
        }
        if (url === '/api/dashboards') {
          return new Response(JSON.stringify([]), { status: 200 })
        }
        if (url === '/api/datasets/samples') {
          return new Response(JSON.stringify(['retail_sales.csv']), { status: 200 })
        }
        if (url === '/api/datasets/ds-1') {
          return new Response(JSON.stringify(mockDatasetDetail), { status: 200 })
        }
        if (url === '/api/datasets/ds-1/overview') {
          return new Response(JSON.stringify(mockOverview), { status: 200 })
        }
        if (url.startsWith('/api/datasets/ds-1/preview')) {
          return new Response(
            JSON.stringify({
              columns: mockDatasetDetail.columns,
              rows: [{ c0_order_date: '2025-01-04', c1_region: 'Europe', c2_revenue: 1250.5 }],
              total_rows: 120,
              page: 1,
              page_size: 25,
              total_pages: 5,
              mode: 'page',
            }),
            { status: 200 },
          )
        }
        if (url === '/api/query/parse-nl') {
          return new Response(
            JSON.stringify({
              understood: true,
              ambiguous: false,
              confidence: 0.9,
              explanation: 'Mapped your request to an aggregated query.',
              provider: 'local_rule_based',
              structured_query: {
                dataset_id: 'ds-1',
                group_by: ['c1_region'],
                aggregations: [{ column_id: 'c2_revenue', func: 'sum', alias: 'sum_rev' }],
                limit: 100,
              },
              clarification_prompt: null,
              options: [],
              unsupported_reason: null,
            }),
            { status: 200 },
          )
        }
        return new Response(JSON.stringify({}), { status: 200 })
      }),
    )
  })

  it('renders sidebar navigation, overview metrics, and switches to explorer and query builder', async () => {
    const user = userEvent.setup()
    render(<App />)

    await waitFor(() => {
      expect(screen.getByText('Column Profile & Schema')).toBeInTheDocument()
    })

    // Check real metrics rendered
    expect(screen.getByText('120')).toBeInTheDocument()
    expect(screen.getByText('12.1 KB')).toBeInTheDocument()
    expect(screen.getByText('Order Date')).toBeInTheDocument()
    expect(screen.getAllByText('Revenue').length).toBeGreaterThan(0)

    // Navigate to Dataset Explorer
    await user.click(screen.getByRole('button', { name: 'Dataset Explorer' }))
    await waitFor(() => {
      expect(screen.getByText('1250.5')).toBeInTheDocument()
    })

    // Navigate to Query Builder and test NL parser preview
    await user.click(screen.getByRole('button', { name: 'Query Builder' }))
    const nlInput = screen.getByLabelText('Natural language question')
    await user.type(nlInput, 'Show total revenue by region')
    await user.click(screen.getByRole('button', { name: /Interpret Question/i }))
    await waitFor(() => {
      expect(screen.getByText('Mapped your request to an aggregated query.')).toBeInTheDocument()
    })
  })
})
