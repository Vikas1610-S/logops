import React, { useEffect, useRef, useState } from 'react'
import { api } from './api'
import Overview from './components/Overview.jsx'
import LiveLogs from './components/LiveLogs.jsx'
import PriorityView from './components/PriorityView.jsx'
import Network from './components/Network.jsx'
import Agents from './components/Agents.jsx'

const TABS = [
  ['overview', 'Overview'],
  ['live', 'Live Logs'],
  ['priority', 'Priority Errors'],
  ['network', 'Airlines & Airports'],
  ['agents', 'AI Agents']
]

function useLive() {
  const [data, setData] = useState(null)
  const [connected, setConnected] = useState(false)
  const [newOnes, setNewOnes] = useState([])
  useEffect(() => {
    let es
    let retry
    const open = () => {
      es = new EventSource('/api/stream')
      es.onopen = () => setConnected(true)
      es.onmessage = (e) => {
        const d = JSON.parse(e.data)
        setData(d)
        if (d.new?.length) setNewOnes((p) => [...d.new.slice().reverse(), ...p].slice(0, 200))
      }
      es.onerror = () => {
        setConnected(false)
        es.close()
        retry = setTimeout(open, 3000)
      }
    }
    open()
    return () => { es && es.close(); clearTimeout(retry) }
  }, [])
  return { data, connected, newOnes }
}

export default function App() {
  const [tab, setTab] = useState('overview')
  const [azure, setAzure] = useState(false)
  const { data, connected, newOnes } = useLive()
  const [paused, setPaused] = useState(false)
  const frozen = useRef(null)
  if (!paused) frozen.current = data
  const view = frozen.current

  useEffect(() => { api.health().then((h) => setAzure(h.azureOpenAI)).catch(() => {}) }, [])

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <div className="logo"><span>◆</span></div>
          <div>
            <div className="brand-title">SKYTEAM <b>LogOps</b></div>
            <div className="brand-sub">check-in error intelligence · agentic</div>
          </div>
        </div>
        <nav className="tabs">
          {TABS.map(([k, l]) => (
            <button type="button" key={k} className={tab === k ? 'tab active' : 'tab'} onClick={() => setTab(k)}>{l}</button>
          ))}
        </nav>
        <div className="actions">
          <span className={'pill ' + (connected ? 'ok' : 'bad')}><i className="dot" />{connected ? 'LIVE' : 'OFFLINE'}</span>
          <span className={'pill ' + (azure ? 'ai' : 'muted')}>{azure ? 'Azure OpenAI' : 'Rules mode'}</span>
          <button type="button" className="ghost" onClick={() => setPaused(!paused)}>{paused ? '▶ Resume' : '❚❚ Pause'}</button>
          <a className="cta" href={api.excelUrl}>⇩ Excel</a>
        </div>
      </header>

      {view?.summary?.alerts?.length > 0 && (
        <div className="alertbar">
          <span className="alert-tag">ANOMALY</span>
          <div className="marquee">
            {view.summary.alerts.map((a, i) => <span key={i}>⚠ {a.message}</span>)}
          </div>
        </div>
      )}

      <main className="content">
        {!view && <div className="empty">Waiting for the log stream… start the backend and mock log server.</div>}
        {view && tab === 'overview' && <Overview data={view} />}
        {view && tab === 'live' && <LiveLogs data={view} newOnes={newOnes} />}
        {view && tab === 'priority' && <PriorityView summary={view.summary} />}
        {view && tab === 'network' && <Network summary={view.summary} />}
        {view && tab === 'agents' && <Agents data={view} azure={azure} />}
      </main>
      <footer className="foot">
        Excel auto-refresh: {view?.excel?.last || '—'} · rows {view?.excel?.rows ?? 0} · synthetic data only
      </footer>
    </div>
  )
}
