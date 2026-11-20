import { useState } from 'react'
import { amount, formula, metricName, useResource, words, type BenchmarkRow, type Cell, type Panel, type Snapshot } from '../api'
import { EvidenceDrawer, LoadState, Receipt } from '../components/EvidenceDrawer'

export function Benchmarks({ scope }: {scope: Snapshot}) {
  const panel = useResource<Panel>('/api/v1/benchmarks', scope)
  const [year, setYear] = useState('')
  const [order, setOrder] = useState('dictionary')
  const [selected, select] = useState<{row: BenchmarkRow; cell: Cell} | null>(null)
  if (!panel.data) return <section className="panel"><h2>Financial comparison</h2><LoadState {...panel} label="benchmarks"/></section>
  const { rows, facts } = panel.data
  if (!rows.length) return <p className="notice">No financial periods in this snapshot.</p>
  const years = [...new Set(rows.map(row => row.fiscal_year))].sort((a, b) => b - a)
  const displayYear = year || String(years[0])
  const peers = rows.filter(row => String(row.fiscal_year) === displayYear)
  const metrics = peers[0].cells.map(cell => cell.metric)
  if (order !== 'dictionary') metrics.sort((a, b) => metricName(a).localeCompare(metricName(b)) * (order === 'asc' ? 1 : -1))
  const cautions = [...new Set(peers.flatMap(row => row.cautions))]
  return <><section className="panel">
    <div className="panel-head"><h2>Financial comparison</h2><div className="controls">
      <label>Fiscal year<select aria-label="Fiscal year" value={displayYear} onChange={e => setYear(e.target.value)}>{years.map(y => <option key={y}>{y}</option>)}</select></label>
      <label>Metric order<select value={order} onChange={e => setOrder(e.target.value)}><option value="dictionary">Statement order</option>
        <option value="asc">A–Z</option><option value="desc">Z–A</option></select></label>
    </div></div>
    <div className="scroll"><table className="bench" aria-label="Financial comparison"><thead><tr><th>Metric</th>
      {peers.map(row => <th key={row.ticker}>{row.ticker}<small>End {row.period_end ?? 'unavailable'}</small></th>)}</tr></thead>
      <tbody>{metrics.map(metric => <tr key={metric}><th scope="row">{metricName(metric)}</th>
        {peers.map(row => {
          const cell = row.cells.find(c => c.metric === metric)
          return <td key={row.ticker}>{cell ? <button className={'cell ' + (cell.value === null ? 'missing' : '')}
            aria-label={row.ticker + ' FY' + row.fiscal_year + ' ' + metricName(metric)}
            onClick={() => select({row, cell})}>{cell.value === null ? 'Unavailable' : amount(cell.value, cell.unit)}</button> : 'Unavailable'}</td>
        })}</tr>)}</tbody></table></div>
  </section><aside className="notice"><h3>Comparability</h3>{cautions.map(c => <p key={c}>{c}</p>)}</aside>
  {selected && <EvidenceDrawer title="Financial cell" close={() => select(null)}>
    <span className="badge">{selected.row.ticker} · FY{selected.row.fiscal_year}</span>
    <h3>{metricName(selected.cell.metric)}</h3><strong className="big-number">{selected.cell.value === null ? 'Unavailable' : amount(selected.cell.value, selected.cell.unit)}</strong>
    <dl className="pairs"><dt>Fiscal period</dt><dd>{selected.row.period_start ?? 'Unavailable'} to {selected.row.period_end ?? 'Unavailable'}</dd>
      <dt>Basis</dt><dd>{words(selected.cell.kind)}</dd><dt>Formula</dt><dd>{formula(selected.cell.formula_id)}</dd>
      <dt>Mapping</dt><dd>{panel.data.mapping_version ?? 'Unavailable'}</dd></dl>
    {selected.cell.missing_reason && <p className="warning">Missing value · {words(selected.cell.missing_reason)}</p>}
    <h3>Ordered operands</h3><ol className="operands">{selected.cell.operands.map(op => <li key={op.role}><b>{words(op.role)}</b>
      {op.fact_id ? <Receipt id={op.fact_id} fact={facts[op.fact_id]}/> : <p>{words(op.missing_reason ?? 'missing_operand')}</p>}</li>)}</ol>
    {selected.cell.selection_notes.map(n => <details key={n.fact_id}><summary>{words(n.reason)}</summary><Receipt id={n.fact_id} fact={facts[n.fact_id]}/></details>)}
    {selected.cell.statement_reference && <details><summary>Statement evidence</summary><pre>{JSON.stringify(selected.cell.statement_reference, null, 2)}</pre></details>}
  </EvidenceDrawer>}</>
}
