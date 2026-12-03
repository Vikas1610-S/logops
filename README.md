# SkyTeam LogOps – Agentic Check-in Error Intelligence

Mock log server + Python/FastAPI agent backend + React live dashboard + live Excel export.
Synthetic data only.

```
mock_log_server.py  ──writes──▶  backend/logs/skyteam_live.log
                                        │ (tail -f)
main.py (FastAPI :8000)
  Ingest & Correlate Agent  → stitches Response / Request / timings by Consumer+Provider+Trace+Session
  Classifier Agent          → Business / Validate / Internal / Technical Error
  Payload Validator Agent   → checks request JSON (birthDate present? gender valid? passport expired?)
  Business Rule Agent       → departed / closed / non-specific provider errors
  Performance Agent         → backendResponseTime vs hubResponseTime → who is slow
  Internal Error Agent      → hub crash on incomplete payloads
  Priority & Routing Agent  → P1–P4, Route To team, escalation of repeating signatures
  Anomaly Watch Agent       → spikes per provider (last 2 min vs baseline)
  Insight Agent             → Azure OpenAI insights (rule fallback)
  LogOps Copilot            → Q&A over live data (Azure OpenAI, rule fallback)
        │                         │
   SSE /api/stream           Excel auto-refresh (output/skyteam_errors_live.xlsx)
        ▼
React UI (:5173) – Overview · Live Logs · Priority Errors · Airlines & Airports · AI Agents
```

## Output columns
Consumer · Provider · errorDescription · errorReason · Source · Error Status · Error status reason · pnr · Count · DepStationCode
(+ Priority, Route To, Recommended Action, Last Seen)

## Run on Mac

Terminal 1 – backend
```
cd skyteam-logops/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python main.py
```

Terminal 2 – mock log server (same venv)
```
cd skyteam-logops/backend
source .venv/bin/activate
python mock_log_server.py --seed 500 --rate 3
```

Terminal 3 – frontend
```
cd skyteam-logops/frontend
npm install
npm run dev
```
Open http://localhost:5173

## Azure OpenAI
Fill in `backend/.env`:
```
AZURE_OPENAI_ENDPOINT=https://<resource>.openai.azure.com
AZURE_OPENAI_API_KEY=<key>
AZURE_OPENAI_DEPLOYMENT=<deployment name>
AZURE_OPENAI_API_VERSION=2024-10-21
```
Restart `main.py`. Without keys everything still works in rules mode.

## Demo controls (mock server :9000)
```
curl -X POST "http://localhost:9000/burst?count=60&scenario=technical_backend&provider=KE&dep=ICN"
curl -X POST "http://localhost:9000/control?rate=10"
curl -X POST "http://localhost:9000/control?running=false"
curl "http://localhost:9000/generate?count=1000" -o bulk.log
python mock_log_server.py --file-only 5000
```
Scenarios: business_unspecified, business_multi, business_simple, validate_birthdate_present,
validate_birthdate_missing, validate_gender, validate_expired, internal_selectpax, technical_backend, technical_hub

## Excel
- `GET /api/export/excel` (button in UI) – download now
- `backend/output/skyteam_errors_live.xlsx` – rewritten every `EXCEL_REFRESH_SECONDS`
- Sheets: Priority View · Live View (formula KPIs, charts, anomaly alerts) · By Airline (+ consumer×provider heatmap) · By Airport · All Incidents · Legend

## Priority logic
| Priority | Typical cause | Route To |
|---|---|---|
| P1 | Hub crash on incomplete payload; timeout leg ≥ 10000 | Hub Platform / Provider PSS |
| P2 | False validation (birthDate present but rejected), non-specific provider error, enum mismatch | Provider Integration / Provider PSS |
| P3 | Consumer sent bad/missing data (no birthDate, gender `#####`) | Consumer App |
| P4 | Expected business rule (departed, closed, expired passport) | No action / UX |
Signatures with ≥ 20 hits are escalated one level.

## Use your real logs
UI → Live Logs → paste lines → Analyze, or `POST /api/ingest {"text": "..."}`,
or point `LOG_FILE` in `.env` to your log file.

Airline/airport master data lives in `backend/reference.py` – edit to match current SkyTeam membership.
"# logops" 
