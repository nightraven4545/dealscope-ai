import { useState, type FormEvent } from 'react'
import { errorMessage, jsonWrite, request, words, type Answer, type Decision, type Mode, type Review, type Snapshot, type Source } from '../api'
import { PassageDrawer } from '../components/EvidenceDrawer'

export function Evidence({ scope, ticker }: {scope: Snapshot; ticker: string}) {
  const [question, setQuestion] = useState('')
  const [year, setYear] = useState('')
  const [section, setSection] = useState('')
  const [mode, setMode] = useState<Mode>('keyword')
  const [answerMode, setAnswerMode] = useState('passages')
  const [answer, setAnswer] = useState<Answer>()
  const [submitted, setSubmitted] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [source, setSource] = useState<Source>()
  const [decisions, setDecisions] = useState<Record<string, Decision>>({})
  const [pending, setPending] = useState('')
  async function ask(e: FormEvent) {
    e.preventDefault()
    if (busy || pending || !question.trim()) return
    setBusy(true); setError(''); setAnswer(undefined); setDecisions({}); setSubmitted(question.trim())
    try {
      setAnswer(await request<Answer>('/api/v1/questions', scope, jsonWrite('POST', {
        question: question.trim(), tickers: [ticker], years: year ? [Number(year)] : [],
        sections: section.trim() ? [section.trim()] : [], retrieval_mode: mode, answer_mode: answerMode,
      })))
    } catch (e) { setError(errorMessage(e)) } finally { setBusy(false) }
  }
  async function decide(id: string, status: Decision) {
    setPending(id); setError('')
    try {
      const review = await request<Review>('/api/v1/findings/' + encodeURIComponent(id), scope,
        jsonWrite('PATCH', { review_status: status }))
      setDecisions(old => ({ ...old, [review.finding_id]: review.review_status }))
    } catch (e) { setError(errorMessage(e)) } finally { setPending('') }
  }
  function review(id: string, limitation?: string | null) {
    return <div className="review">
      <span role="status">{pending === id ? 'Saving…' : decisions[id] ?? 'Pending review'}</span>
      <button disabled={!!pending || !!limitation || decisions[id] === 'accepted'} onClick={() => decide(id, 'accepted')}>Accept</button>
      <button className="secondary" disabled={!!pending || decisions[id] === 'rejected'} onClick={() => decide(id, 'rejected')}>Reject</button>
      {limitation && <small>{words(limitation)}</small>}
    </div>
  }
  return <><form className="panel query" onSubmit={ask}>
    <label htmlFor="question">Diligence question</label><textarea id="question" rows={2} maxLength={2000}
      value={question} onChange={e => setQuestion(e.target.value)} placeholder="Ask a question about the selected filings" required/>
    <div className="controls">
      <label>Fiscal year<select aria-label="Fiscal year" value={year} onChange={e => setYear(e.target.value)}><option value="">All years</option>
        <option>2024</option><option>2025</option></select></label>
      <label>Section<input value={section} maxLength={160} onChange={e => setSection(e.target.value)} placeholder="All sections"/></label>
      <label>Retrieval<select aria-label="Retrieval" value={mode} onChange={e => setMode(e.target.value as Mode)}>
        <option value="keyword">Keyword</option><option value="vector">Vector</option><option value="hybrid">Hybrid</option></select></label>
      <label>Answer mode<select value={answerMode} onChange={e => setAnswerMode(e.target.value)}>
        <option value="passages">Passages</option><option value="synthesize">Request synthesis</option></select></label>
      <button type="submit" disabled={busy || !!pending || !question.trim()}>Search filings</button>
    </div></form>
    {error && <p className="warning" role="alert">{error}</p>}
    {busy && <p role="status" className="notice">Searching filings…</p>}
    {!busy && !answer && !error && <p className="notice">Submit a diligence question to retrieve source passages for {ticker}.</p>}
    {answer && <div className="evidence-results"><div><section className="panel pad answer"><h2>{words(answer.status)}</h2><p>{submitted}</p>
      <div className="tags"><span>Retrieval used <b>{answer.retrieval_mode_used}</b></span><span>Synthesis <b>{words(answer.synthesis_status)}</b></span>
        <span>Confidence <b>{words(answer.confidence_label)}</b></span></div>
      {answer.warnings.map(w => <p className="warning" key={w}>{w === 'embedding_unavailable'
        ? 'Embedding unavailable. Retrieval fell back to keyword.' : words(w)}</p>)}
      {answer.limitations.map(l => <p key={l}>{l}</p>)}
      {answer.suggested_question && <p><b>Management follow-up</b> · {answer.suggested_question}</p>}
    </section>
    {answer.claims.length > 0 && <section className="panel"><h2>Claims</h2>{answer.claims.map(claim => <article className="entry" key={claim.finding_id}>
      <h3>{claim.text}</h3>
      {claim.supports.map(support => {
        const cited = answer.sources.find(s => s.chunk_id === support.chunk_id && claim.citation_ids.includes(s.chunk_id))
        return <div key={support.chunk_id}><blockquote>{support.quote}</blockquote>{cited ?
          <button className="link" onClick={() => setSource(cited)}>Citation · {cited.chunk_id}</button> : <p>Source unavailable</p>}</div>
      })}
      {review(claim.finding_id)}</article>)}</section>}</div>
    <section className="panel source-panel" aria-label="Retrieved passages"><h2>Retrieved passages <span className="ticker-tag">{answer.sources.length}</span></h2>
      {!answer.sources.length && <p className="pad">No matching passage.</p>}
      {answer.sources.map(p => <article key={p.chunk_id} className="entry">
        <div className="source-line"><strong>{p.ticker} · FY{p.fiscal_year}</strong><span>{p.section}</span><span>Rank {p.rank}</span></div>
        <blockquote>{p.excerpt}</blockquote><button className="link" onClick={() => setSource(p)}>Open pinned passage</button>
        {review(p.finding_id, p.review_limitation)}
      </article>)}</section></div>}
    {source && <PassageDrawer source={source} scope={scope} close={() => setSource(undefined)}/>}
  </>
}
