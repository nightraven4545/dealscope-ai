import { useEffect, useRef, useState } from 'react'
import { errorMessage, formula, request, useResource, type BriefData, type Snapshot, type Source } from '../api'
import { LoadState, PassageDrawer, Receipt } from '../components/EvidenceDrawer'

export function Brief({ scope, ticker }: {scope: Snapshot; ticker: string}) {
  const path = '/api/v1/brief?company=' + ticker
  const result = useResource<BriefData>(path, scope)
  const [fresh, setFresh] = useState<BriefData>()
  const [source, setSource] = useState<Source>()
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const key = JSON.stringify(['dealscope.notes', scope.dataset_mode, scope.snapshot_id, ticker])
  const [storageError, setStorageError] = useState('')
  const [notes, setNotes] = useState('')
  const active = useRef<AbortController | null>(null)
  useEffect(() => {
    try { setNotes(localStorage.getItem(key) ?? '') }
    catch { setStorageError('Browser storage unavailable. Notes are temporary.') }
    return () => active.current?.abort()
  }, [key])
  function edit(value: string) {
    setNotes(value)
    try { localStorage.setItem(key, value); setStorageError('') }
    catch { setStorageError('Browser storage unavailable. Notes are temporary.') }
  }
  async function deliver(action: 'copy' | 'export') {
    const controller = new AbortController()
    active.current = controller
    setBusy(true); setMessage('')
    try {
      const current = await request<BriefData>(path, scope, { signal: controller.signal })
      if (controller.signal.aborted) return
      if (current.company !== ticker) throw new Error('The brief belongs to a different company.')
      setFresh(current)
      if (!current.exportable) { setMessage('Export blocked after checking the latest brief.'); return }
      const payload = JSON.stringify({ ...current, findings: current.findings.map(f => f.metric_evidence
        ? { ...f, metric_evidence: { ...f.metric_evidence, formula: formula(f.metric_evidence.formula_id) } } : f),
        reviewer_notes: { author: 'Reviewer', storage: 'browser-local', text: notes } }, null, 2)
      if (action === 'copy') {
        await navigator.clipboard.writeText(payload)
        setMessage('Brief copied.')
      } else {
        const url = URL.createObjectURL(new Blob([payload], { type: 'application/json' }))
        const a = document.createElement('a')
        a.href = url; a.download = [scope.dataset_mode, ticker, scope.snapshot_id, 'brief.json'].join('-')
        a.click()
        window.setTimeout(() => URL.revokeObjectURL(url), 1000)
        setMessage('Brief exported.')
      }
    } catch (e) { if (!controller.signal.aborted) setMessage(errorMessage(e)) }
    finally { if (!controller.signal.aborted) setBusy(false) }
  }
  const brief = fresh ?? result.data
  if (!brief) return <LoadState {...result} label="brief"/>
  return <><div className="brief-tools"><span className="badge">{ticker} · Review brief</span><div>
    <button className="secondary" disabled={busy} onClick={() => { setFresh(undefined); setMessage(''); result.retry() }}>Refresh</button>
    <button className="secondary" disabled={!brief.exportable || busy} onClick={() => deliver('copy')}>Copy brief</button>
    <button disabled={!brief.exportable || busy} onClick={() => deliver('export')}>Export JSON</button></div></div>
    {(message || busy) && <p role="status" className="notice">{busy ? 'Checking current evidence…' : message}</p>}
    {!brief.exportable && <p className="warning">{brief.blocking_finding_ids.length ?
      'Export blocked. Unverified findings · ' + brief.blocking_finding_ids.join(', ') : 'Export requires an accepted, verified finding.'}</p>}
    <section className="panel"><h2>Accepted findings</h2>{!brief.findings.length && <p className="pad">No accepted findings.</p>}
      {brief.findings.map(f => <article className="entry" key={f.finding_id}><h3>{f.text}</h3>
        {f.citation_ids.map(id => { const s = brief.source_log.find(s => s.chunk_id === id)
          return s ? <button key={id} className="link" onClick={() => setSource(s)}>Citation · {id}</button> : <p key={id}>Citation unavailable · {id}</p>
        })}
        {f.metric_evidence && <details><summary>Formula and operands</summary><p>{formula(f.metric_evidence.formula_id)}</p>
          <ol>{f.metric_evidence.operands.map(op => <li key={op.role}>{op.role}<Receipt id={op.fact_id} fact={brief.facts[op.fact_id]}/></li>)}</ol></details>}
      </article>)}</section>
    <div className="brief-grid"><section className="panel"><h2>Unresolved questions</h2>{brief.open_questions.length ?
      <ul>{brief.open_questions.map(q => <li key={q.question_id}>{q.text}</li>)}</ul> : <p className="pad">No unresolved questions.</p>}</section>
      <section className="panel"><h2>Source log</h2>{brief.source_log.length ?
        <ul>{brief.source_log.map(s => <li key={s.chunk_id}><button className="link" onClick={() => setSource(s)}>{s.ticker} · FY{s.fiscal_year} · {s.section}</button></li>)}</ul>
        : <p className="pad">No accepted sources.</p>}</section></div>
    <section className="panel pad"><label htmlFor="notes">Reviewer notes</label><small>Browser-local draft for this dataset, snapshot and company.</small>
      <textarea id="notes" rows={3} value={notes} onChange={e => edit(e.target.value)}/>{storageError && <p role="alert">{storageError}</p>}</section>
    <section className="notice"><h3>Limitations</h3>{brief.limitations.map(l => <p key={l}>{l}</p>)}</section>
    {source && <PassageDrawer source={source} scope={scope} close={() => setSource(undefined)}/>}
  </>
}
