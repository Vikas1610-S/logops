import React, { useEffect, useMemo, useState } from 'react'
import { api, STATUS_COLORS } from '../api'
import { Card, Code, Prio, Status } from './ui.jsx'

const COLS = ['Priority', 'Consumer', 'Provider', 'errorDescription', 'errorReason', 'Source', 'Error Status', 'Error status reason', 'pnr', 'Count', 'DepStationCode', 'Route To']

export default function PriorityView({ summary }) {
  const [rows, setRows] = useState([])
  const [f, setF] = useState({ priority: '', status: '', provider: '', consumer: '', airport: '', q: '' })
  const [limit, setLimit] = useState(150)
  const [sort, setSort] = useState({ key: 'Priority', dir: 1 })

  useEffect(() => {
    const load = () => api.priority().then(setRows).catch(() => {})
    load()
    const t = setInterval(load, 5000)
    return () => clearInterval(t)
  }, [])

  const filtered = useMemo(() => {
    const q = f.q.toLowerCase()
    const out = rows.filter((r) =>
      (!f.priority || r.Priority === f.priority) && (!f.status || r['Error Status'] === f.status) &&
      (!f.provider || r.Provider === f.provider) && (!f.consumer || r.Consumer === f.consumer) &&
      (!f.airport || r.DepStationCode === f.airport) && (!q || JSON.stringify(r).toLowerCase().includes(q)))
    return out.sort((a, b) => {
      const x = a[sort.key], y = b[sort.key]
      if (x === y) return b.Count - a.Count
      return (x > y ? 1 : -1) * sort.dir
    })
  }, [rows, f, sort])

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const opts = (arr) => [...new Set(arr)].sort()

  return (
    <div className="grid">
      <Card title={`Priority error view · ${filtered.length} groups`} right={<a className="cta" href={api.excelUrl}>⇩ Export to Excel</a>} className="span-12">
        <div className="filters">
          <select value={f.priority} onChange={set('priority')}><option value="">All priorities</option>{['P1', 'P2', 'P3', 'P4'].map((p) => <option key={p}>{p}</option>)}</select>
          <select value={f.status} onChange={set('status')}><option value="">All statuses</option>{Object.keys(STATUS_COLORS).map((p) => <option key={p}>{p}</option>)}</select>
          <select value={f.consumer} onChange={set('consumer')}><option value="">All consumers</option>{opts(rows.map((r) => r.Consumer)).map((p) => <option key={p}>{p}</option>)}</select>
          <select value={f.provider} onChange={set('provider')}><option value="">All providers</option>{opts(rows.map((r) => r.Provider)).map((p) => <option key={p}>{p}</option>)}</select>
          <select value={f.airport} onChange={set('airport')}><option value="">All airports</option>{opts(rows.map((r) => r.DepStationCode)).map((p) => <option key={p}>{p}</option>)}</select>
          <input placeholder="Search PNR, reason…" value={f.q} onChange={set('q')} />
        </div>
        <div className="tbl-wrap">
          <table className="tbl sticky">
            <thead>
              <tr>{COLS.map((c) => (
                <th key={c} className={c === 'Count' ? 'num click' : 'click'} onClick={() => setSort({ key: c, dir: sort.key === c ? -sort.dir : 1 })}>
                  {c}{sort.key === c ? (sort.dir > 0 ? ' ▲' : ' ▼') : ''}
                </th>
              ))}</tr>
            </thead>
            <tbody>
              {filtered.slice(0, limit).map((r, i) => (
                <tr key={i}>
                  <td><Prio p={r.Priority} up={r.escalated} /></td>
                  <td><Code c={r.Consumer} title={r.ConsumerName} /></td>
                  <td><Code c={r.Provider} title={r.ProviderName} /></td>
                  <td>{r.errorDescription}</td>
                  <td>{r.errorReason}</td>
                  <td>{r.Source}</td>
                  <td><Status s={r['Error Status']} /></td>
                  <td className="reason">{r['Error status reason']}</td>
                  <td className="mono">{r.pnr}</td>
                  <td className="num"><b>{r.Count}</b></td>
                  <td className="mono">{r.DepStationCode}</td>
                  <td>{r['Route To']}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {filtered.length > limit && <button type="button" className="ghost more" onClick={() => setLimit(limit + 200)}>Show more ({filtered.length - limit} left)</button>}
      </Card>
    </div>
  )
}
