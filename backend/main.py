import asyncio
import json
import os
import threading
import time
from collections import deque

from dotenv import load_dotenv
from fastapi import Body, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

import llm
from agents import AgentHub, aggregate, summarize
from excel_export import build_workbook
from parser import LogParser
from reference import AIRLINES, AIRPORTS

load_dotenv()
BASE = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE, os.getenv("LOG_FILE", "logs/skyteam_live.log"))
EXCEL_FILE = os.path.join(BASE, os.getenv("EXCEL_FILE", "output/skyteam_errors_live.xlsx"))
EXCEL_REFRESH = int(os.getenv("EXCEL_REFRESH_SECONDS", "60"))
MAX_INCIDENTS = int(os.getenv("MAX_INCIDENTS", "50000"))

hub = AgentHub()
parser = LogParser()
incidents = deque(maxlen=MAX_INCIDENTS)
raw_tail = deque(maxlen=400)
lock = threading.Lock()
meta = {"lines": 0, "lastExcel": None, "excelRows": 0, "cache": None, "cacheAt": 0, "insights": None}

app = FastAPI(title="SkyTeam LogOps API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def ingest(text, prs=None):
    prs = prs or parser
    rows = []
    for tx in prs.feed(text) + prs.flush():
        rows += hub.process(tx)
    with lock:
        raw_tail.extend(l for l in text.splitlines() if l.strip())
        meta["lines"] += text.count("\n")
        incidents.extend(rows)
    return rows


def tailer():
    pos, inode = 0, None
    while True:
        try:
            st = os.stat(LOG_FILE)
            if inode != st.st_ino or st.st_size < pos:
                pos, inode = 0, st.st_ino
            if st.st_size > pos:
                with open(LOG_FILE, "r", encoding="utf-8", errors="ignore") as f:
                    f.seek(pos)
                    chunk = f.read()
                    pos = f.tell()
                cut = chunk.rfind("\n")
                if cut >= 0:
                    pos -= len(chunk[cut + 1:].encode("utf-8"))
                    ingest(chunk[:cut + 1])
            else:
                with lock:
                    rows = [r for tx in parser.flush() for r in hub.process(tx)]
                    incidents.extend(rows)
        except FileNotFoundError:
            pass
        except Exception as ex:
            print("tailer error:", ex)
        time.sleep(1)


def excel_writer():
    while True:
        time.sleep(EXCEL_REFRESH)
        try:
            export()
        except Exception as ex:
            print("excel refresh skipped:", ex)


def summary():
    if time.time() - meta["cacheAt"] > 1.5 or meta["cache"] is None:
        with lock:
            snap = list(incidents)
        meta["cache"] = summarize(snap, hub)
        meta["cacheAt"] = time.time()
    return meta["cache"]


def export():
    with lock:
        snap = list(incidents)
    build_workbook(snap, summarize(snap, hub), EXCEL_FILE)
    meta["lastExcel"] = time.strftime("%H:%M:%S")
    meta["excelRows"] = len(snap)
    return EXCEL_FILE


@app.on_event("startup")
def start():
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    threading.Thread(target=tailer, daemon=True).start()
    threading.Thread(target=excel_writer, daemon=True).start()


def clean(i):
    return {k: v for k, v in i.items() if not k.startswith("_") and k != "raw"}


@app.get("/api/health")
def health():
    return {"ok": True, "logFile": LOG_FILE, "incidents": len(incidents), "lines": meta["lines"],
            "azureOpenAI": llm.configured(), "lastExcel": meta["lastExcel"]}


@app.get("/api/reference")
def reference():
    return {"airlines": AIRLINES, "airports": {k: {"city": v[0], "lat": v[1], "lon": v[2]} for k, v in AIRPORTS.items()}}


@app.get("/api/summary")
def get_summary():
    return summary()


@app.get("/api/incidents")
def get_incidents(limit: int = 300, status: str = None, priority: str = None, provider: str = None,
                  consumer: str = None, airport: str = None, q: str = None):
    with lock:
        snap = list(incidents)
    out = []
    for i in reversed(snap):
        if status and i["Error Status"] != status: continue
        if priority and i["Priority"] != priority: continue
        if provider and i["Provider"] != provider: continue
        if consumer and i["Consumer"] != consumer: continue
        if airport and i["DepStationCode"] != airport: continue
        if q and q.lower() not in json.dumps(clean(i)).lower(): continue
        out.append(clean(i))
        if len(out) >= limit: break
    return out


@app.get("/api/incidents/{iid}")
def incident(iid: int):
    with lock:
        for i in incidents:
            if i["id"] == iid:
                return {**clean(i), "raw": i["raw"]}
    return {"error": "not found"}


@app.get("/api/priority")
def priority_view(limit: int = 500):
    with lock:
        snap = list(incidents)
    rows = hub.priority.escalate(aggregate(snap))
    return rows[:limit]


@app.get("/api/raw")
def raw(limit: int = 150):
    with lock:
        return list(raw_tail)[-limit:]


@app.get("/api/agents")
def agents():
    return {"agents": [a.view() for a in hub.all()], "feed": list(hub.feed)[:40], "azureOpenAI": llm.configured()}


@app.post("/api/agents/insights")
def insights():
    meta["insights"] = hub.insight.run(summary())
    meta["insights"]["at"] = time.strftime("%H:%M:%S")
    return meta["insights"]


@app.get("/api/agents/insights")
def last_insights():
    return meta["insights"] or insights()


@app.post("/api/agents/ask")
def ask(payload: dict = Body(...)):
    with lock:
        sample = [clean(i) for i in list(incidents)[-40:]]
    return hub.ask.run(payload.get("question", ""), summary(), sample)


@app.post("/api/ingest")
def ingest_text(payload: dict = Body(...)):
    manual = LogParser()
    rows = ingest(payload.get("text", "") + "\n", manual)
    extra = [r for tx in manual.flush(force=True) for r in hub.process(tx)]
    with lock:
        incidents.extend(extra)
    return {"incidents": [clean(r) for r in rows + extra]}
    return {"incidents": [clean(r) for r in rows]}


@app.get("/api/export/excel")
def excel():
    path = export()
    return FileResponse(path, filename=f"SkyTeam_LogOps_{time.strftime('%Y%m%d_%H%M%S')}.xlsx",
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/api/stream")
async def stream():
    async def gen():
        last_id = 0
        while True:
            with lock:
                snap = list(incidents)
                tail = list(raw_tail)[-40:]
            new = [clean(i) for i in snap if i["id"] > last_id][-50:]
            if snap:
                last_id = snap[-1]["id"]
            payload = {"summary": summary(), "new": new, "tail": tail,
                       "agents": [a.view() for a in hub.all()], "feed": list(hub.feed)[:25],
                       "excel": {"last": meta["lastExcel"], "rows": meta["excelRows"]}}
            yield f"data: {json.dumps(payload, default=str)}\n\n"
            await asyncio.sleep(2)
    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("API_PORT", "8000")))
