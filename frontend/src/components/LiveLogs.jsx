import React, { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { Card, Code, Prio, Status } from './ui.jsx'

function colorize(line) {
  const m = line.match(/^(\[[^\]]+\])(\[[^\]]+\])(\[[^\]]+\])(\[[^\]]+\])(\[[^\]]+\])(\[[^\]]+\])(\[[^\]]+\])>>>>([A-Za-z]+):(.*)$/)
  if (!m) return <span className="lj">{line}</span>
  const kind = m[8]
  const err = /error|time out/i.test(m[9])
  return (
    <>
      <span className="lt">{m[1]}</span><span className="lc">{m[2]}</span><span className="lp">{m[3]}</span>
      <span className="lm">{m[4]}{m[5]}{m[6]}</span><span className="lo">{m[7]}</span>
      <span className="la">&gt;&gt;&gt;&gt;</span>
      <span className={kind === 'Response' ? (err ? 'lr err' : 'lr') : kind.includes('Time') ? 'lr warn' : 'lq'}>{kind}</span>
      <span className="lj">:{m[9]}</span>
    </>
  )
}

export default function LiveLogs({ data, newOnes }) {
  const box = useRef(null)
  const [sel, setSel] = useState(null)
  const [paste, setPaste] = useState('')
  const [parsed, setParsed] = useState(null)
  useEffect(() => { if (box.current) box.current.scrollTop = box.current.scrollHeight }, [data.tail])

  const open = (id) => api.incident(id).then(setSel)
  const analyze = () => api.ingest(paste).then((r) => setParsed(r.incidents))

  return (
    <div className="grid">
      <Card title="Raw log tail" right={<span className="hint">streaming · skyteam_live.log</span>} className="span-7">
        <div className="terminal" ref={box}>
          {data.tail.map((l, i) => <div key={i} className="tline">{colorize(l)}</div>)}
        </div>
      </Card>
      <Card title="Classified as they land" className="span-5">
        <div className="stream">
          {newOnes.slice(0, 60).map((i) => (
            <button type="button" key={i.id} className="stream-row" onClick={() => open(i.id)}>
              <Prio p={i.Priority} />
              <div className="stream-main">
                <div><Code c={i.Consumer} /> → <Code c={i.Provider} /> · {i.Operation} · <b>{i.pnr}</b> @ {i.DepStationCode}</div>
                <div className="sub"><Status s={i['Error Status']} /> {i['Error status reason']}</div>
              </div>
            </button>
          ))}
        </div>
      </Card>

      {sel && (
        <Card title={`Incident #${sel.id} · ${sel.Consumer}→${sel.Provider} · PNR ${sel.pnr}`} right={<button type="button" className="ghost" onClick={() => setSel(null)}>✕</button>} className="span-12">
          <div className="detail">
            <div className="kv">
              {['Error Status', 'Priority', 'errorDescription', 'errorReason', 'Source', 'Error status reason', 'Route To', 'Recommended Action', 'Agent', 'Confidence', 'DepStationCode', 'Trace', 'Session', 'backendResponseTime', 'hubResponseTime'].map((k) => (
                <div key={k}><span>{k}</span><b>{String(sel[k] ?? '—')}</b></div>
              ))}
            </div>
            <pre className="terminal small">{sel.raw}</pre>
          </div>
        </Card>
      )}

      <Card title="Paste real log lines → run the agents" className="span-12">
        <textarea className="paste" value={paste} onChange={(e) => setPaste(e.target.value)} placeholder="[2026-10-07T14:35:00.000][DL][AM][0123-456-789][Internal123456][Session12345][BPtrigger]>>>>Response:{...}" />
        <div className="row"><button type="button" className="cta" onClick={analyze} disabled={!paste.trim()}>Analyze</button><span className="hint">Parsed incidents are added to the live dataset and Excel.</span></div>
        {parsed && (
          <table className="tbl">
            <thead><tr><th>Priority</th><th>Consumer</th><th>Provider</th><th>Error Status</th><th>errorReason</th><th>Error status reason</th><th>pnr</th><th>Dep</th></tr></thead>
            <tbody>{parsed.map((r) => (
              <tr key={r.id}><td><Prio p={r.Priority} /></td><td>{r.Consumer}</td><td>{r.Provider}</td><td><Status s={r['Error Status']} /></td><td>{r.errorReason}</td><td className="reason">{r['Error status reason']}</td><td>{r.pnr}</td><td>{r.DepStationCode}</td></tr>
            ))}</tbody>
          </table>
        )}
      </Card>
    </div>
  )
}
