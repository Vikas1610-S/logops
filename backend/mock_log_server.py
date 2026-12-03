import argparse
import os
import random
import threading
import time
from collections import deque
from datetime import datetime

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from generator import SCENARIOS, generate, generate_block

load_dotenv()
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.getenv("LOG_FILE", "logs/skyteam_live.log"))
state = {"rate": float(os.getenv("MOCK_RATE_PER_SEC", "2")), "running": True, "written": 0}
tail = deque(maxlen=2000)
lock = threading.Lock()

app = FastAPI(title="SkyTeam Mock Log Server")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def write(text):
    with lock:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(text)
        tail.extend(text.splitlines())
        state["written"] += text.count(">>>>Request:{\"pnr\"")


def loop():
    while True:
        if state["running"] and state["rate"] > 0:
            write(generate_block(datetime.now()))
            time.sleep(max(0.02, random.expovariate(state["rate"])))
        else:
            time.sleep(0.5)


@app.get("/health")
def health():
    return {"ok": True, "logFile": LOG_FILE, **state}


@app.post("/control")
def control(rate: float = Query(None), running: bool = Query(None)):
    if rate is not None:
        state["rate"] = max(0.0, min(rate, 200.0))
    if running is not None:
        state["running"] = running
    return state


@app.post("/burst")
def burst(count: int = 50, scenario: str = "technical_backend", provider: str = None, dep: str = None):
    names = [s for s, _ in SCENARIOS]
    if scenario not in names:
        return {"error": f"scenario must be one of {names}"}
    write("".join(generate_block(datetime.now(), scenario=scenario, provider=provider, dep=dep) for _ in range(min(count, 5000))))
    return {"written": count, "scenario": scenario}


@app.get("/scenarios")
def scenarios():
    return [s for s, _ in SCENARIOS]


@app.get("/tail", response_class=PlainTextResponse)
def get_tail(lines: int = 200):
    return "\n".join(list(tail)[-lines:])


@app.get("/generate", response_class=PlainTextResponse)
def gen(count: int = 100, minutes: int = 60):
    return generate(min(count, 20000), spread_minutes=minutes)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=300)
    ap.add_argument("--rate", type=float, default=None)
    ap.add_argument("--port", type=int, default=int(os.getenv("MOCK_PORT", "9000")))
    ap.add_argument("--file-only", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    if a.file_only:
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            f.write(generate(a.file_only))
        print(f"Wrote {a.file_only} error transactions to {LOG_FILE}")
        raise SystemExit
    if a.rate is not None:
        state["rate"] = a.rate
    if a.seed:
        write(generate(a.seed, spread_minutes=30))
    threading.Thread(target=loop, daemon=True).start()
    print(f"Mock log server writing to {LOG_FILE} at ~{state['rate']}/sec")
    uvicorn.run(app, host="0.0.0.0", port=a.port, log_level="warning")
