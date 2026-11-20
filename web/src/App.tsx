import { useEffect, useState } from 'react'
import { useResource, type CompanyPage, type Ready } from './api'
import { LoadState } from './components/EvidenceDrawer'
import { Overview } from './screens/Overview'
import { Benchmarks } from './screens/Benchmarks'
import { Evidence } from './screens/Evidence'
import { Risks } from './screens/Risks'
import { Brief } from './screens/Brief'

const screens = ['Overview', 'Benchmarks', 'Evidence', 'Risks', 'Brief'] as const
type Screen = typeof screens[number]
function currentScreen(): Screen {
  return screens.find(name => '#' + name.toLowerCase() === location.hash) ?? 'Overview'
}

function Brand() {
  return <div className="brand"><span className="brand-mark" aria-hidden="true"><i/><i/><i/></span>DealScope <small>AI</small></div>
}

export function App() {
  const companies = useResource<CompanyPage>('/api/v1/companies')
  if (!companies.data) return <main className="startup"><Brand/><h1>Analyst workbench</h1>
    {companies.error && <h2>Companies unavailable</h2>}<LoadState {...companies} label="companies"/></main>
  return <Workbench key={companies.data.snapshot_id} page={companies.data}/>
}

function Workbench({ page }: {page: CompanyPage}) {
  const [screen, setScreen] = useState<Screen>(currentScreen)
  const [ticker, setTicker] = useState(page.items[0]?.ticker ?? '')
  const ready = useResource<Ready>('/api/v1/ready', page)
  useEffect(() => {
    const change = () => setScreen(currentScreen())
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  useEffect(() => {
    document.title = screen + ' | DealScope AI'
    window.scrollTo(0, 0)
  }, [screen])
  return <div className="shell">
    <a className="skip" href="#main-content" onClick={e => { e.preventDefault(); document.getElementById('main-content')?.focus() }}>Skip to content</a>
    <aside className="rail"><Brand/><nav aria-label="Workbench">
      {screens.map((name, i) => <a key={name} href={'#' + name.toLowerCase()}
        aria-current={name === screen ? 'page' : undefined}>
        <span className={'nav-icon nav-' + i} aria-hidden="true">{['▦', '▥', '≡', '△', '▤'][i]}</span>{name}
      </a>)}
    </nav><div className="rail-bottom"><span className="status-dot"/>Local workbench</div></aside>
    <div className="workspace"><header className="context">
      <label>Company<select aria-label="Company" value={ticker} disabled={!ticker} onChange={e => setTicker(e.target.value)}>
        {page.items.map(c => <option key={c.ticker} value={c.ticker}>{c.ticker} · {c.name}</option>)}
      </select></label>
      <div><span>Snapshot date</span><time>{page.snapshot_date}</time>
        <small className="snapshot-id mono" title={page.snapshot_id}>{page.snapshot_id}</small></div>
      <div><span>Last ingest</span>Unavailable</div>
      <div><span>Dataset</span><strong className="badge">{page.dataset_mode}</strong></div>
      <div className="health"><span>API status</span>{ready.data ? <strong><i className="status-dot"/>Ready</strong> :
        ready.error ? <button title={ready.error} onClick={ready.retry}>Unavailable · Retry</button> : 'Checking…'}</div>
    </header>
    <main id="main-content" tabIndex={-1}>
      <div className="heading"><div className="eyebrow">Analyst workbench</div><h1>{({
        Overview: 'Coverage overview', Benchmarks: 'Peer benchmarks', Evidence: 'Evidence workbench',
        Risks: 'Risk register', Brief: 'Diligence brief',
      })[screen]}</h1></div>
      {page.dataset_mode === 'fixture' && <p className="fixture-strip"><span aria-hidden="true">◇</span> Fictional dataset · Offline fixture records</p>}
      {screen === 'Overview' && <Overview scope={page} ticker={ticker}/>}
      {!ticker && screen !== 'Overview' && <p className="notice">This snapshot contains no companies.</p>}
      {ticker && <div key={ticker}>
        {screen === 'Benchmarks' && <Benchmarks scope={page}/>}
        <div hidden={screen !== 'Evidence'}><Evidence scope={page} ticker={ticker}/></div>
        {screen === 'Risks' && <Risks scope={page} ticker={ticker}/>}
        {screen === 'Brief' && <Brief scope={page} ticker={ticker}/>}
      </div>}
    </main></div>
  </div>
}
