import React from 'react'
import { Area, AreaChart, Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { PRIORITY_COLORS, STATUS_COLORS } from '../api'
import { Card, Code, Kpi, Prio, Status, fmt } from './ui.jsx'

const tip = { contentStyle: { background: '#111114', border: '1px solid #2a2a30', borderRadius: 12, color: '#eee' }, itemStyle: { color: '#ddd' } }
const STATUSES = Object.keys(STATUS_COLORS)

export default function Overview({ data }) {
  const s = data.summary
  const k = s.kpis
  return (
    <div className="grid">
      <div className="kpis span-12">
        <Kpi label="Total errors" value={fmt(k.total)} sub="correlated transactions" />
        <Kpi label="P1 critical" value={fmt(k.p1)} sub="fix now" tone="red" />
        <Kpi label="P2 high" value={fmt(k.p2)} sub="integration defects" tone="amber" />
        <Kpi label="PNRs impacted" value={fmt(k.pnrs)} />
        <Kpi label="Airports" value={k.airports} sub={`${k.providers} provider airlines`} />
        <Kpi label="Actionable" value={k.actionable + '%'} sub={`AI confidence ${Math.round(k.avgConfidence * 100)}%`} tone="lime" />
      </div>

      <Card title="Error flow · per minute" className="span-8">
        <ResponsiveContainer width="100%" height={260}>
          <AreaChart data={s.timeline}>
            <defs>
              {STATUSES.map((st) => (
                <linearGradient key={st} id={'g' + st.replace(' ', '')} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={STATUS_COLORS[st]} stopOpacity={0.6} />
                  <stop offset="100%" stopColor={STATUS_COLORS[st]} stopOpacity={0.02} />
                </linearGradient>
              ))}
            </defs>
            <XAxis dataKey="minute" stroke="#555" fontSize={11} tickLine={false} />
            <YAxis stroke="#555" fontSize={11} tickLine={false} axisLine={false} width={30} />
            <Tooltip {...tip} />
            {STATUSES.map((st) => (
              <Area key={st} type="monotone" dataKey={st} stackId="1" stroke={STATUS_COLORS[st]} fill={`url(#g${st.replace(' ', '')})`} strokeWidth={2} />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      </Card>

      <Card title="Error segregation" className="span-4">
        <div className="donut">
          <ResponsiveContainer width="100%" height={200}>
            <PieChart>
              <Pie data={s.byStatus} dataKey="count" nameKey="status" innerRadius={62} outerRadius={88} paddingAngle={3} stroke="none">
                {s.byStatus.map((x) => <Cell key={x.status} fill={STATUS_COLORS[x.status]} />)}
              </Pie>
              <Tooltip {...tip} />
            </PieChart>
          </ResponsiveContainer>
          <div className="donut-center"><b>{fmt(k.total)}</b><span>errors</span></div>
        </div>
        <div className="legend">
          {s.byStatus.map((x) => (
            <div key={x.status}><Status s={x.status} /><b>{fmt(x.count)}</b></div>
          ))}
        </div>
      </Card>

      <Card title="Priority mix" className="span-4">
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={s.byPriority}>
            <XAxis dataKey="priority" stroke="#555" tickLine={false} />
            <YAxis hide />
            <Tooltip {...tip} cursor={{ fill: '#ffffff08' }} />
            <Bar dataKey="count" radius={[8, 8, 0, 0]}>
              {s.byPriority.map((x) => <Cell key={x.priority} fill={PRIORITY_COLORS[x.priority]} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </Card>

      <Card title="Route to (owner team)" className="span-4">
        <div className="bars">
          {s.byOwner.map((o) => (
            <div className="barrow" key={o.owner}>
              <span>{o.owner}</span>
              <div className="track"><div className="fill" style={{ width: `${(100 * o.count) / (s.byOwner[0]?.count || 1)}%` }} /></div>
              <b>{fmt(o.count)}</b>
            </div>
          ))}
        </div>
      </Card>

      <Card title="Agent activity" className="span-4">
        <div className="feed">
          {data.feed.slice(0, 9).map((f, i) => (
            <div key={i} className="feed-row"><span className="t">{f.t}</span><span className="a">{f.agent.replace(' Agent', '')}</span><span className="m">{f.msg}</span></div>
          ))}
        </div>
      </Card>

      <Card title="Top error signatures" right={<span className="hint">grouped by consumer · provider · reason</span>} className="span-12">
        <table className="tbl">
          <thead><tr><th>Priority</th><th>Consumer</th><th>Provider</th><th>Error Status</th><th>errorReason</th><th>Error status reason</th><th>Route To</th><th className="num">Count</th></tr></thead>
          <tbody>
            {s.topSignatures.slice(0, 10).map((r, i) => (
              <tr key={i}>
                <td><Prio p={r.Priority} up={r.escalated} /></td>
                <td><Code c={r.Consumer} title={r.ConsumerName} /></td>
                <td><Code c={r.Provider} title={r.ProviderName} /></td>
                <td><Status s={r['Error Status']} /></td>
                <td>{r.errorReason}</td>
                <td className="reason">{r['Error status reason']}</td>
                <td>{r['Route To']}</td>
                <td className="num"><b>{r.Count}</b></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  )
}
