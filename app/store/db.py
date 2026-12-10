"""SQLite store. One table of JSON records keeps the schema small."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime

from app import config

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None


def _db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(config.DB_FILE, check_same_thread=False)
        _conn.execute("CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, kind TEXT, retailer_id TEXT,"
                      " call_id TEXT, data TEXT, created_at TEXT)")
    return _conn


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def put(kind: str, data: dict, retailer_id: str = "", call_id: str = "", id: str | None = None) -> dict:
    rec_id = id or new_id(kind[:3].upper())
    rec = {"id": rec_id, "retailer_id": retailer_id, "call_id": call_id, "created_at": now(), **data}
    with _lock:
        _db().execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?,?,?)",
                      (rec_id, kind, retailer_id, call_id, json.dumps(rec, ensure_ascii=False), rec["created_at"]))
        _db().commit()
    return rec


def get(rec_id: str) -> dict | None:
    with _lock:
        row = _db().execute("SELECT data FROM records WHERE id=?", (rec_id,)).fetchone()
    return json.loads(row[0]) if row else None


def all_of(kind: str, retailer_id: str | None = None, include_lab: bool = False) -> list[dict]:
    """Scenario Lab records are hidden unless asked for, so test runs never affect real calling."""
    q, args = "SELECT data FROM records WHERE kind=?", [kind]
    if retailer_id:
        q, args = q + " AND retailer_id=?", args + [retailer_id]
    with _lock:
        rows = _db().execute(q + " ORDER BY created_at DESC, rowid DESC", args).fetchall()
    records = [json.loads(r[0]) for r in rows]
    return records if include_lab else [r for r in records if not r.get("lab")]


def retailers_with(kind: str) -> set[str]:
    return {r["retailer_id"] for r in all_of(kind) if r.get("status", "open") == "open"}


def reset() -> None:
    with _lock:
        _db().execute("DELETE FROM records")
        _db().commit()


def submit_to_oms(order: dict, idempotency_key: str) -> dict:
    """Mock distributor OMS: the same key always returns the same acknowledgement."""
    with _lock:
        key = f"OMS:{idempotency_key}"
        existing = get(key)
        if existing:
            return {**existing, "duplicate": True}
        ack = put("oms", {"ack_id": new_id("ACK"), "order_id": order["order_id"]},
                  order.get("retailer_id", ""), order.get("call_id", ""), id=key)
        return {**ack, "duplicate": False}
