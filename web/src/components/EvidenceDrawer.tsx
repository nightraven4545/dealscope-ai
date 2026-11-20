import { useLayoutEffect, useRef, type ReactNode } from 'react'
import { amount, canonical, useResource, type Fact, type Passage, type Snapshot, type Source } from '../api'

export function LoadState({ error, retry, label }: {error?: string; retry: () => void; label: string}) {
  return <div className="notice">{error ? <><p role="alert">{error}</p><button onClick={retry}>Retry</button></>
    : <p role="status">Loading {label}…</p>}</div>
}

export function FilingLink({ url }: {url: string | null}) {
  const href = canonical(url)
  return href ? <a href={href} target="_blank" rel="noreferrer">Open SEC filing ↗</a> : null
}

export function EvidenceDrawer({ title, close, children }: {title: string; close: () => void; children: ReactNode}) {
  const ref = useRef<HTMLDialogElement>(null)
  useLayoutEffect(() => {
    const el = ref.current!
    const opener = document.activeElement
    el.showModal()
    return () => {
      el.close()
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus()
    }
  }, [])
  return <dialog className="drawer" ref={ref} aria-labelledby="drawer-title" onCancel={e => { e.preventDefault(); close() }}>
    <header><h2 id="drawer-title">{title}</h2><button className="secondary" autoFocus onClick={close}>Close</button></header>
    <div className="drawer-body">{children}</div>
  </dialog>
}

export function Receipt({ id, fact }: {id: string; fact?: Fact}) {
  if (!fact) return <p role="alert">Source receipt unavailable for {id}.</p>
  const ref = fact.statement_reference
  return <section className="receipt">
    <h4>{fact.dataset_mode === 'fixture' ? 'Fictional fixture receipt' : 'SEC fact receipt'}</h4>
    <div className="receipt-value">{amount(fact.value, fact.unit)}</div>
    <p>{fact.taxonomy}:{fact.tag}</p>
    <dl className="pairs">
      <dt>Fact ID</dt><dd className="mono">{id}</dd>
      <dt>Period</dt><dd>{fact.start_date ? fact.start_date + ' to ' : 'As of '}{fact.end_date}</dd>
      <dt>Filing</dt><dd>{fact.form} · {fact.filed_date}</dd>
      <dt>CIK / accession</dt><dd>{fact.cik ?? 'Unavailable'} / {fact.accession ?? 'Unavailable'}</dd>
      <dt>Statement</dt><dd>{String(ref.statement ?? 'Unavailable')} · {String(ref.line_label ?? 'Unavailable')}</dd>
      <dt>Location</dt><dd>{String(ref.row_locator ?? fact.source_locator)}</dd>
    </dl>
    <FilingLink url={fact.canonical_url}/>
    <details><summary>Full source receipt</summary><pre>{JSON.stringify(fact, null, 2)}</pre></details>
  </section>
}

export function PassageDrawer({ source, scope, close }: {source: Source; scope: Snapshot; close: () => void}) {
  const result = useResource<Passage>(source.href, scope)
  const p = result.data
  const fields: (keyof Passage)[] = ['filing_id','chunk_id','section','section_id','source_version_id',
    'ticker','cik','fiscal_year','period_end','filed_date','accession','canonical_url','start_offset',
    'end_offset','excerpt','dataset_mode','snapshot_date','snapshot_id']
  return <EvidenceDrawer title="Pinned passage" close={close}>
    {!p ? <LoadState {...result} label="passage"/> :
      fields.some(key => p[key] !== source[key])
        ? <p role="alert">The pinned passage differs from the cited source.</p> : <>
        <span className="badge">{p.dataset_mode === 'fixture' ? 'Fictional fixture' : 'SEC filing'}</span>
        <h3>{p.ticker} · FY{p.fiscal_year}</h3><p>{p.section}</p>
        <blockquote>{p.excerpt}</blockquote>
        <dl className="pairs">
          <dt>Period end</dt><dd>{p.period_end}</dd><dt>Filed</dt><dd>{p.filed_date}</dd>
          <dt>Accession</dt><dd>{p.accession ?? 'Unavailable'}</dd>
          <dt>Chunk ID</dt><dd className="mono">{p.chunk_id}</dd>
          <dt>Offsets</dt><dd>{p.start_offset}–{p.end_offset}</dd>
          <dt>Source version</dt><dd className="mono">{p.source_version_id}</dd>
          <dt>Snapshot</dt><dd className="mono">{p.snapshot_id}</dd>
        </dl><FilingLink url={p.canonical_url}/>
      </>}
  </EvidenceDrawer>
}
