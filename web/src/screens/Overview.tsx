import { useResource, type BriefData, type CompanyPage, type Filing, type Page, type Panel } from '../api'
import { FilingLink, LoadState } from '../components/EvidenceDrawer'

export function Overview({ scope, ticker }: {scope: CompanyPage; ticker: string}) {
  const heading = scope.dataset_mode === 'fixture' ? 'Fictional companies' : 'Companies'
  return <>
    <section className="stats" aria-label="Cohort coverage">
      <div><span>Companies</span><strong>{scope.total}</strong></div>
      <div><span>Published filings</span><strong>{scope.total === scope.items.length
        ? scope.items.reduce((sum, c) => sum + c.filing_count, 0) : 'Unavailable'}</strong></div>
      <div><span>Review questions · cohort</span><strong className="unknown">Unavailable</strong></div>
    </section>
    <section className="panel"><h2 id="companies-heading">{heading}</h2>
      {scope.items.length ? <div className="scroll"><table aria-labelledby="companies-heading">
        <thead><tr><th>Company</th><th>Ticker</th><th>Filings</th><th>Latest filed date</th></tr></thead>
        <tbody>{scope.items.map(c => <tr key={c.ticker}><th scope="row">{c.name}</th>
          <td className="mono">{c.ticker}</td><td>{c.filing_count}</td><td>{c.latest_filed_date ?? 'Unavailable'}</td>
        </tr>)}</tbody></table></div> : <p className="pad" role="status">This snapshot contains no companies.</p>}
    </section>
    {ticker && <CompanyCoverage key={ticker} scope={scope} ticker={ticker}/>}
    <details className="panel snapshot"><summary>Snapshot details</summary><dl className="pairs">
      <dt>Snapshot ID</dt><dd className="mono">{scope.snapshot_id}</dd>
      <dt>Last ingestion job</dt><dd>Unavailable</dd></dl></details>
  </>
}

function CompanyCoverage({ scope, ticker }: {scope: CompanyPage; ticker: string}) {
  const filings = useResource<Page<Filing>>('/api/v1/companies/' + ticker + '/filings', scope)
  const finance = useResource<Panel>('/api/v1/benchmarks?tickers=' + ticker, scope)
  const brief = useResource<BriefData>('/api/v1/brief?company=' + ticker, scope)
  const cells = finance.data?.rows.flatMap(row => row.cells)
  return <section className="panel"><h2>Filing coverage <span className="ticker-tag">{ticker}</span></h2>
    {!filings.data ? <LoadState {...filings} label="filings"/> : !filings.data.items.length
      ? <p className="pad">No filings in this snapshot.</p> : <div className="scroll"><table aria-label="Filing coverage">
        <thead><tr><th>Form / year</th><th>Period end</th><th>Filed</th><th>Retrieved (UTC)</th><th>Source</th></tr></thead>
        <tbody>{filings.data.items.map(f => <tr key={f.id}><th scope="row">{f.form} · FY{f.fiscal_year}</th>
          <td>{f.period_end}</td><td>{f.filed_date}</td><td>{f.retrieved_at ? new Date(f.retrieved_at).toISOString().replace('T', ' ').slice(0, 19) : 'Unavailable'}</td>
          <td>{f.canonical_url ? <FilingLink url={f.canonical_url}/> : scope.dataset_mode === 'fixture' ? 'Local fixture' : 'Unavailable'}</td></tr>)}</tbody>
      </table></div>}
    <div className="coverage-foot"><span>Financial cells <b>{cells ? cells.filter(c => c.value !== null).length + ' / ' + cells.length
      : finance.error ? 'Unavailable' : 'Loading…'}</b></span>
      <span>Unresolved questions <b>{brief.data?.open_questions.length ?? (brief.error ? 'Unavailable' : 'Loading…')}</b></span>
    </div>
    {finance.error && <details><summary>Financial coverage unavailable</summary><LoadState {...finance} label="financial coverage"/></details>}
    {brief.error && <LoadState {...brief} label="unresolved questions"/>}
  </section>
}
