import React, { useState } from 'react'
import { STATUS_COLORS } from '../api'
import { Card, Code, fmt } from './ui.jsx'

const W = 1000, H = 500
const proj = (lat, lon) => [((lon + 180) / 360) * W, ((90 - lat) / 180) * H]

function AirportMap({ airports }) {
  const [hover, setHover] = useState(null)
  const max = Math.max(1, ...airports.map((a) => a.count))
  const pts = airports.filter((a) => a.lat != null)
  return (
    <div className="map">
      <svg viewBox={`0 40 ${W} ${H - 120}`} preserveAspectRatio="xMidYMid meet">
        <defs>
          <radialGradient id="glow"><stop offset="0%" stopColor="#fff" stopOpacity="0.35" /><stop offset="100%" stopColor="#fff" stopOpacity="0" /></radialGradient>
        </defs>
        {Array.from({ length: 37 }, (_, i) => <line key={'v' + i} x1={i * W / 36} x2={i * W / 36} y1={0} y2={H} className="grat" />)}
        {Array.from({ length: 19 }, (_, i) => <line key={'h' + i} y1={i * H / 18} y2={i * H / 18} x1={0} x2={W} className="grat" />)}
        <line x1={0} x2={W} y1={H / 2} y2={H / 2} className="equator" />
        {pts.map((a) => {
          const [x, y] = proj(a.lat, a.lon)
          const r = 4 + 22 * Math.sqrt(a.count / max)
          const c = STATUS_COLORS[a.top] || '#888'
          return (
            <g key={a.code} onMouseEnter={() => setHover(a)} onMouseLeave={() => setHover(null)} onClick={() => setHover(a)} className="apt">
              <circle cx={x} cy={y} r={r * 1.8} fill="url(#glow)" />
              <circle cx={x} cy={y} r={r} fill={c} fillOpacity="0.35" stroke={c} strokeWidth="1.5" />
              {a.p1 > 0 && <circle cx={x} cy={y} r={r + 4} fill="none" stroke="#f43f5e" strokeDasharray="2 3" className="spin" />}
              <text x={x} y={y - r - 4} textAnchor="middle" className="apt-label">{a.code}</text>
            </g>
          )
        })}
      </svg>
      {hover && (
        <div className="map-tip">
          <b>{hover.code}</b> · {hover.city}<br />{fmt(hover.count)} errors · {hover.p1} P1<br /><span style={{ color: STATUS_COLORS[hover.top] }}>mostly {hover.top}</span>
        </div>
      )}
    </div>
  )
}

function Matrix({ pairs, providers }) {
  const cons = [...new Set(pairs.map((p) => p.consumer))].sort()
  const provs = providers.map((p) => p.code)
  const m = Object.fromEntries(pairs.map((p) => [p.consumer + '|' + p.provider, p.count]))
  const max = Math.max(1, ...pairs.map((p) => p.count))
  return (
    <div className="matrix-wrap">
      <table className="matrix">
        <thead><tr><th>C \ P</th>{provs.map((p) => <th key={p}>{p}</th>)}</tr></thead>
        <tbody>
          {cons.map((c) => (
            <tr key={c}>
              <th>{c}</th>
              {provs.map((p) => {
                const v = m[c + '|' + p] || 0
                return <td key={p} title={`${c} → ${p}: ${v}`} style={{ background: v ? `rgba(139,92,246,${0.12 + 0.88 * v / max})` : 'transparent' }}>{v || ''}</td>
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function Network({ summary }) {
  const provMax = Math.max(1, ...summary.byProvider.map((p) => p.count))
  const statuses = Object.keys(STATUS_COLORS)
  return (
    <div className="grid">
      <Card title="Airport hotspots" right={<span className="hint">bubble = errors · colour = dominant status · dashed ring = P1</span>} className="span-8">
        <AirportMap airports={summary.byAirport} />
      </Card>
      <Card title="Top airports" className="span-4">
        <div className="bars">
          {summary.byAirport.slice(0, 12).map((a) => (
            <div className="barrow" key={a.code}>
              <span><Code c={a.code} /> {a.city}</span>
              <div className="track"><div className="fill" style={{ width: `${100 * a.count / (summary.byAirport[0]?.count || 1)}%`, background: STATUS_COLORS[a.top] }} /></div>
              <b>{a.count}</b>
            </div>
          ))}
        </div>
      </Card>
      <Card title="Provider airlines · error mix" className="span-6">
        <div className="bars">
          {summary.byProvider.map((p) => (
            <div className="barrow tall" key={p.code}>
              <span><Code c={p.code} /> {p.name} {p.skyteam ? <em className="st">SkyTeam</em> : <em className="nst">partner</em>}</span>
              <div className="track stack" style={{ width: `${100 * p.count / provMax}%` }}>
                {statuses.map((s) => p[s] ? <div key={s} style={{ flex: p[s], background: STATUS_COLORS[s] }} title={`${s}: ${p[s]}`} /> : null)}
              </div>
              <b>{p.count}{p.p1 ? <small className="p1"> · {p.p1} P1</small> : null}</b>
            </div>
          ))}
        </div>
      </Card>
      <Card title="Consumer × Provider heatmap" right={<span className="hint">who calls whom and fails</span>} className="span-6">
        <Matrix pairs={summary.pairs} providers={summary.byProvider} />
      </Card>
    </div>
  )
}
