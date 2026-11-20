import { useEffect, useState } from 'react'

export interface Snapshot {
  dataset_mode: 'fixture' | 'sec'
  snapshot_date: string
  snapshot_id: string
}
export interface Company {
  ticker: string
  name: string
  cik: string | null
  filing_count: number
  latest_filed_date: string | null
}
export interface Page<T> extends Snapshot {
  items: T[]
  total: number
  limit: number
  offset: number
}
export type CompanyPage = Page<Company>
export interface Filing {
  id: string
  form: string
  fiscal_year: number
  period_end: string
  filed_date: string
  retrieved_at: string | null
  accession: string | null
  canonical_url: string | null
  parse_status: string
}
export interface Ready extends Snapshot { status: 'ready'; database: 'ok'; schema: 'current' }
export interface Operand { role: string; fact_id: string | null; missing_reason?: string | null }
export interface Fact {
  dataset_mode: Snapshot['dataset_mode']
  ticker: string
  fiscal_year: number
  cik: string | null
  taxonomy: string
  tag: string
  unit: string
  value: string
  period_type: string
  start_date: string | null
  end_date: string
  period_days: number | null
  form: string
  accession: string | null
  filed_date: string
  accepted_at: string | null
  canonical_url: string | null
  companyfacts_url: string | null
  source_version_id: string
  artifact_sha256: string
  source_locator: string
  json_pointer: string
  filing_context: Record<string, unknown>
  statement_reference: Record<string, unknown>
}
export interface Cell {
  metric: string
  kind: 'as_filed' | 'derived'
  value: string | null
  unit: string
  formula_id: string | null
  operands: Operand[]
  missing_reason: string | null
  selection_notes: {fact_id: string; accession: string | null; reason: string}[]
  statement_reference: Record<string, unknown> | null
}
export interface BenchmarkRow {
  ticker: string
  fiscal_year: number
  period_start: string | null
  period_end: string | null
  cautions: string[]
  cells: Cell[]
}
export interface Panel extends Snapshot {
  mapping_version: string | null
  rows: BenchmarkRow[]
  facts: Record<string, Fact>
}
export interface Passage extends Snapshot {
  filing_id: string
  chunk_id: string
  ticker: string
  cik: string | null
  fiscal_year: number
  period_end: string
  filed_date: string
  accession: string | null
  canonical_url: string | null
  source_version_id: string
  section: string
  section_id: string
  start_offset: number
  end_offset: number
  excerpt: string
}
export interface Source extends Passage { href: string }
export interface MetricEvidence {
  ticker: string
  fiscal_year: number
  metric: string
  value: string
  unit: string
  formula_id: string | null
  mapping_version: string
  operands: {role: string; fact_id: string}[]
}
export interface Finding {
  finding_id: string
  text: string
  citation_ids: string[]
  metric_evidence: MetricEvidence | null
}
export type Mode = 'keyword' | 'vector' | 'hybrid'
export interface Answer extends Snapshot {
  question_id: string
  status: 'answered' | 'passages_only' | 'insufficient_evidence'
  retrieval_mode_used: Mode
  synthesis_status: string
  confidence_label: string
  claims: (Finding & {supports: {chunk_id: string; quote: string}[]})[]
  sources: (Source & {rank: number; finding_id: string; review_limitation: string | null})[]
  warnings: string[]
  limitations: string[]
  suggested_question: string | null
}
export type Decision = 'accepted' | 'rejected'
export interface Review extends Finding, Snapshot { review_status: Decision }
export interface Risk extends Snapshot {
  items: {
    risk: string
    status: 'disclosed' | 'not_found_in_sources' | 'requires_primary_diligence'
    periods: {
      fiscal_year: number
      period_end: string | null
      citations: (Source & {quote: string; quote_start: number; quote_end: number})[]
      missing_reason: string | null
    }[]
    wording_change: string | null
    limitations: string[]
  }[]
}
export interface BriefData extends Snapshot {
  company: string
  findings: Finding[]
  open_questions: {question_id: string; text: string}[]
  source_log: Source[]
  facts: Record<string, Fact>
  limitations: string[]
  exportable: boolean
  blocking_finding_ids: string[]
}

export function words(code: string) {
  return code.replaceAll('_', ' ')
}
export function errorMessage(error: unknown) {
  return error instanceof TypeError ? 'Check that the local API is running.'
    : error instanceof Error ? error.message : 'The request failed.'
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}
function isCompany(value: unknown): value is Company {
  return record(value) && typeof value.ticker === 'string' && typeof value.name === 'string'
    && (value.cik === null || typeof value.cik === 'string') && typeof value.filing_count === 'number'
    && (value.latest_filed_date === null || typeof value.latest_filed_date === 'string')
}

export async function request<T extends Snapshot>(path: string, scope?: Snapshot, init?: RequestInit): Promise<T> {
  const base = import.meta.env.VITE_API_ORIGIN || window.location.origin
  if (!path.startsWith('/api/v1/')) throw new Error('Invalid API path.')
  const response = await fetch(new URL(path, base), { ...init, cache: 'no-store' })
  if (!response.ok) {
    let message = `The API returned HTTP ${response.status}.`
    if (response.headers.get('content-type')?.includes('application/json')) {
      const body: unknown = await response.json()
      if (record(body) && record(body.error) && typeof body.error.message === 'string') {
        message = body.error.message
        if (typeof body.error.request_id === 'string') message += ` Request ID ${body.error.request_id}.`
      }
    }
    throw new Error(message)
  }
  const data = await response.json()
  if (!record(data) || !['sec', 'fixture'].includes(String(data.dataset_mode))
      || typeof data.snapshot_date !== 'string' || typeof data.snapshot_id !== 'string') {
    throw new Error('The API returned an invalid or unpublished snapshot.')
  }
  if (path === '/api/v1/companies' && (!Array.isArray(data.items) || !data.items.every(isCompany)
      || typeof data.total !== 'number' || typeof data.limit !== 'number' || typeof data.offset !== 'number')) {
    throw new Error('The API returned an invalid company list.')
  }
  if (scope && (scope.snapshot_id !== data.snapshot_id || scope.dataset_mode !== data.dataset_mode)) {
    throw new Error('The active snapshot changed. Reload the workbench to continue.')
  }
  return data as T
}

export function jsonWrite(method: 'POST' | 'PATCH', body: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

export function useResource<T extends Snapshot>(path: string, scope?: Snapshot) {
  const [attempt, setAttempt] = useState(0)
  const key = JSON.stringify([path, scope?.dataset_mode, scope?.snapshot_id, attempt])
  const [result, setResult] = useState<{key: string; data?: T; error?: string}>()
  useEffect(() => {
    const controller = new AbortController()
    request<T>(path, scope, { signal: controller.signal }).then(
      data => { if (!controller.signal.aborted) setResult({ key, data }) },
      error => { if (!controller.signal.aborted) setResult({ key, error: errorMessage(error) }) },
    )
    return () => controller.abort()
  }, [key, path, scope])
  const current = result?.key === key ? result : undefined
  return { data: current?.data, error: current?.error, retry: () => setAttempt(i => i + 1) }
}

export function canonical(url: string | null) {
  return url && /^https:\/\/www\.sec\.gov\/Archives\/edgar\/data\/[\w./-]+$/.test(url) ? url : undefined
}

export function formula(id: string | null) {
  const expressions: Record<string, string> = {
    gross_margin: '100 × gross profit / revenue',
    operating_margin: '100 × operating income / revenue',
    revenue_yoy: '100 × (current revenue − prior revenue) / prior revenue',
    fcf_proxy: 'Operating cash flow − cash purchases of PP&E',
  }
  return id ? expressions[id] ?? id : 'As filed'
}

const metricLabels: Record<string, string> = {
  revenue: 'Net sales / revenue', gross_profit: 'Gross profit', net_income: 'Net income attributable to parent',
  operating_income: 'Operating income', operating_cash_flow: 'Operating cash flow', capex: 'Cash purchases of PP&E',
  accounts_receivable: 'Current receivables, net', inventory: 'Inventory, net', gross_margin: 'Gross margin',
  operating_margin: 'Operating margin', revenue_yoy: 'Revenue growth, YoY', fcf_proxy: 'FCF proxy',
}
export const metricName = (id: string) => metricLabels[id] ?? words(id)
export function amount(value: string, unit: string) {
  const [whole, decimals] = value.split('.')
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + (decimals ? '.' + decimals : '')
  return unit === 'percent' ? grouped + '%' : grouped + ' ' + unit
}
