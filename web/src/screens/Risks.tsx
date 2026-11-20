import { Fragment, useState } from 'react'
import { useResource, words, type Risk, type Snapshot, type Source } from '../api'
import { LoadState, PassageDrawer } from '../components/EvidenceDrawer'

function ChangedWording({ quote, other }: {quote: string; other?: string}) {
  if (!other || quote === other) return <>{quote}</>
  // Keep the original text and whitespace. Mark the span between the common ends.
  const tokens = quote.split(/(\s+)/)
  const peer = other.split(/(\s+)/)
  const limit = Math.min(tokens.length, peer.length)
  let start = 0, suffix = 0
  while (start < limit && tokens[start] === peer[start]) start++
  while (suffix < limit - start && tokens.at(-1 - suffix) === peer.at(-1 - suffix)) suffix++
  const end = tokens.length - suffix
  return <>{tokens.slice(0, start).join('')}<mark>{tokens.slice(start, end).join('')}</mark>{tokens.slice(end).join('')}</>
}

export function Risks({ scope, ticker }: {scope: Snapshot; ticker: string}) {
  const data = useResource<Risk>('/api/v1/risks?company=' + ticker, scope)
  const [sort, setSort] = useState('category')
  const [expanded, expand] = useState('')
  const [source, setSource] = useState<Source>()
  if (!data.data) return <LoadState {...data} label="risk register"/>
  const items = [...data.data.items].sort((a, b) => sort === 'status'
    ? a.status.localeCompare(b.status) || a.risk.localeCompare(b.risk) : a.risk.localeCompare(b.risk))
  const years = [...new Set(items.flatMap(r => r.periods.map(p => p.fiscal_year)))].sort()
  return <section className="panel"><div className="panel-head"><h2>Disclosures <span className="ticker-tag">{ticker}</span></h2>
    <label>Sort by<select value={sort} onChange={e => setSort(e.target.value)}><option value="category">Category</option>
      <option value="status">Disclosure status</option></select></label></div>
    {!items.length ? <p className="pad">No risk categories available.</p> : <div className="scroll"><table className="risks" aria-label="Risk disclosures">
      <thead><tr><th>Category</th><th>Disclosure status</th>{years.map(y => <th key={y}>FY{y}</th>)}<th>Wording</th></tr></thead>
      <tbody>{items.map(r => <Fragment key={r.risk}><tr>
        <th scope="row"><button className="link category" aria-expanded={expanded === r.risk}
          onClick={() => expand(expanded === r.risk ? '' : r.risk)}>{words(r.risk)} <small aria-hidden="true">⌄</small></button></th>
        <td><span className={'risk-status ' + r.status}>{words(r.status)}</span></td>
        {years.map(y => { const p = r.periods.find(p => p.fiscal_year === y)
          return <td key={y}>{p?.citations.length ? 'Cited excerpt' : words(p?.missing_reason ?? 'unavailable')}</td>
        })}<td>{r.wording_change ? words(r.wording_change) : 'Unavailable'}</td></tr>
        {expanded === r.risk && <tr><td colSpan={years.length + 3}><div className="period-grid">{r.periods.map(p =>
          <section key={p.fiscal_year}><h3>FY{p.fiscal_year}</h3><small>Period end {p.period_end ?? 'unavailable'}</small>
            {p.citations.map(c => <div key={c.chunk_id}><blockquote><ChangedWording quote={c.quote} other={r.wording_change === 'different_wording'
              ? r.periods.find(peer => peer.fiscal_year !== p.fiscal_year)?.citations[0]?.quote : undefined}/></blockquote>
              <button className="link" onClick={() => setSource(c)}>{c.section} · Open cited excerpt</button></div>)}
            {p.missing_reason && <p>{words(p.missing_reason)}</p>}
          </section>)}</div>{r.limitations.map(l => <p key={l}>{l}</p>)}</td></tr>}</Fragment>)}</tbody>
    </table></div>}
    {source && <PassageDrawer source={source} scope={scope} close={() => setSource(undefined)}/>}
  </section>
}
