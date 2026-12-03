const j = (r) => r.json()
export const api = {
  summary: () => fetch('/api/summary').then(j),
  priority: () => fetch('/api/priority?limit=1000').then(j),
  incidents: (params = {}) => fetch('/api/incidents?' + new URLSearchParams(Object.fromEntries(Object.entries(params).filter(([, v]) => v)))).then(j),
  incident: (id) => fetch(`/api/incidents/${id}`).then(j),
  agents: () => fetch('/api/agents').then(j),
  insights: () => fetch('/api/agents/insights', { method: 'POST' }).then(j),
  ask: (question) => fetch('/api/agents/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question }) }).then(j),
  ingest: (text) => fetch('/api/ingest', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) }).then(j),
  health: () => fetch('/api/health').then(j),
  excelUrl: '/api/export/excel'
}

export const STATUS_COLORS = {
  'Business Error': '#8b5cf6',
  'Validate Error': '#22d3ee',
  'Internal Error': '#f97316',
  'Technical Error': '#f43f5e'
}
export const PRIORITY_COLORS = { P1: '#f43f5e', P2: '#f59e0b', P3: '#eab308', P4: '#84cc16' }
