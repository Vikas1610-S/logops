import React, { useEffect, useState } from 'react'
import { api } from '../api'
import { Card, fmt } from './ui.jsx'

const FLOW = [
  ['ingest'],
  ['classifier'],
  ['validator', 'business', 'performance', 'internal'],
  ['priority'],
  ['anomaly', 'insight', 'copilot']
]
const ICON = { ingest: '⇣', classifier: '◎', validator: '✓', business: '✈', performance: '⏱', internal: '⚙', priority: '▲', anomaly: '⚡', insight: '✦', copilot: '💬' }

export default function Agents({ data, azure }) {
  const byKey = Object.fromEntries(data.agents.map((a) => [a.key, a]))
  const [ins, setIns] = useState(null)
  const [busy, setBusy] = useState(false)
  const [q, setQ] = useState('')
  const [chat, setChat] = useState([])

  const run = () => { setBusy(true); api.insights().then(setIns).finally(() => setBusy(false)) }
  useEffect(() => { run() }, [])

  const ask = (text) => {
    const question = (text ?? q).trim()
    if (!question) return
    setChat((c) => [...c, { who: 'you', text: question }])
    setQ('')
    api.ask(question).then((r) => setChat((c) => [...c, { who: 'ai', text: r.answer, engine: r.engine }]))
  }

  return (
    <div className="grid">
      <Card title="Agent pipeline" right={<span className="hint">{azure ? 'LLM agents on Azure OpenAI' : 'LLM agents in rules fallback – add keys to backend/.env'}</span>} className="span-12">
        <div className="flow">
          {FLOW.map((col, i) => (
            <React.Fragment key={i}>
              <div className="flow-col">
                {col.map((k) => {
                  const a = byKey[k]
                  if (!a) return null
                  return (
                    <div key={k} className={'agent ' + a.status}>
                      <div className="agent-top"><span className="agent-ico">{ICON[k]}</span><b>{a.name}</b><i className="pulse" /></div>
                      <div className="agent-role">{a.role}</div>
                      <div className="agent-meta"><span>{fmt(a.processed)} processed</span></div>
                      <div className="agent-last">{a.lastAction}</div>
                    </div>
                  )
                })}
              </div>
              {i < FLOW.length - 1 && <div className="flow-arrow">→</div>}
            </React.Fragment>
          ))}
        </div>
      </Card>

      <Card title="AI insights" right={<button type="button" className="cta" onClick={run} disabled={busy}>{busy ? 'Thinking…' : '✦ Run Insight Agent'}</button>} className="span-7">
        {ins && (
          <>
            <div className="headline">{ins.headline}</div>
            <div className="hint">engine: {ins.engine} {ins.at ? '· ' + ins.at : ''}</div>
            <div className="insights">
              {(ins.insights || []).map((x, i) => (
                <div key={i} className={'insight ' + (x.severity || '')}>
                  <div className="insight-title">{x.title}</div>
                  <div className="insight-detail">{x.detail}</div>
                  <div className="insight-foot"><span>Owner: <b>{x.owner}</b></span><span>→ {x.action}</span></div>
                </div>
              ))}
            </div>
            <div className="watch">
              <div><h4>Airline watch</h4>{(ins.airlineWatch || []).map((w, i) => <div key={i}>{w}</div>)}</div>
              <div><h4>Airport watch</h4>{(ins.airportWatch || []).map((w, i) => <div key={i}>{w}</div>)}</div>
            </div>
          </>
        )}
      </Card>

      <Card title="LogOps Copilot" className="span-5">
        <div className="chat">
          {chat.length === 0 && (
            <div className="suggest">
              {['Which provider has the most P1 errors?', 'Which airports are worst right now?', 'Are birthDate validations real or false?', 'What should Hub Platform fix first?'].map((s) => (
                <button type="button" key={s} onClick={() => ask(s)}>{s}</button>
              ))}
            </div>
          )}
          {chat.map((m, i) => <div key={i} className={'msg ' + m.who}>{m.text}{m.engine && <small> · {m.engine}</small>}</div>)}
        </div>
        <form className="ask" onSubmit={(e) => { e.preventDefault(); ask() }}>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about errors, airlines, airports…" />
          <button type="submit" className="cta">Ask</button>
        </form>
      </Card>
    </div>
  )
}
