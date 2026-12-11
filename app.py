import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "signals.db"
WEBHOOK_SECRET = os.getenv("TV_WEBHOOK_SECRET", "CHANGE_ME")

app = FastAPI(title="GOLD AI PRO")

app.mount(
    "/static",
    StaticFiles(directory=BASE / "static"),
    name="static"
)

def init_db():
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            received_at TEXT NOT NULL,
            ticker TEXT,
            action TEXT NOT NULL,
            price TEXT,
            timeframe TEXT
        )
        """)

@app.on_event("startup")
def startup():
    init_db()

@app.get("/")
def home():
    return FileResponse(BASE / "static" / "index.html")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/webhook/tradingview")
async def webhook(request: Request):
    payload = await request.json()

    if payload.get("secret") != WEBHOOK_SECRET:
        raise HTTPException(401, "Invalid secret")

    action = str(payload.get("action", "")).upper()

    allowed = {
        "STRONG BUY", "STRONG SELL",
        "EARLY BUY", "EARLY SELL",
        "SL HIT", "TP HIT"
    }

    if action not in allowed:
        raise HTTPException(400, "Invalid signal")

    received = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
        INSERT INTO signals
        (received_at, ticker, action, price, timeframe)
        VALUES (?, ?, ?, ?, ?)
        """, (
            received,
            payload.get("ticker", "XAUUSD"),
            action,
            str(payload.get("price", "")),
            str(payload.get("timeframe", ""))
        ))

    return {"ok": True}

@app.get("/api/signals")
def signals():
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute("""
        SELECT * FROM signals
        ORDER BY id DESC LIMIT 30
        """).fetchall()

    return [dict(row) for row in rows]
