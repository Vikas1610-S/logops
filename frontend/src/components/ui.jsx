import React from 'react'
import { PRIORITY_COLORS, STATUS_COLORS } from '../api'

export const Card = ({ title, right, children, className = '' }) => (
  <section className={'card ' + className}>
    {(title || right) && (
      <div className="card-head">
        <h3>{title}</h3>
        <div>{right}</div>
      </div>
    )}
    {children}
  </section>
)

export const Kpi = ({ label, value, sub, tone }) => (
  <div className={'kpi ' + (tone || '')}>
    <div className="kpi-label">{label}</div>
    <div className="kpi-value">{value}</div>
    {sub && <div className="kpi-sub">{sub}</div>}
  </div>
)

export const Prio = ({ p, up }) => (
  <span className="prio" style={{ background: PRIORITY_COLORS[p] + '22', color: PRIORITY_COLORS[p], borderColor: PRIORITY_COLORS[p] + '66' }}>
    {p}{up ? ' ↑' : ''}
  </span>
)

export const Status = ({ s }) => (
  <span className="status" style={{ color: STATUS_COLORS[s] || '#aaa' }}>
    <i style={{ background: STATUS_COLORS[s] || '#aaa' }} />{s}
  </span>
)

export const Code = ({ c, title }) => <span className="code" title={title}>{c}</span>

export const fmt = (n) => (n ?? 0).toLocaleString()
