"""SQLite storage for LLM usage events."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """CREATE TABLE IF NOT EXISTS usage_events(
 id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL NOT NULL, project TEXT NOT NULL,
 model TEXT NOT NULL, prompt_tokens INTEGER NOT NULL, completion_tokens INTEGER NOT NULL,
 total_tokens INTEGER NOT NULL, estimated_cost REAL NOT NULL, latency_ms REAL NOT NULL,
 status_code INTEGER NOT NULL)"""


class UsageStore:
    def __init__(self, path=":memory:"):
        self.path = str(path)
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._memory_conn = None
        if self.path == ":memory:":
            self._memory_conn = sqlite3.connect(self.path, check_same_thread=False)
            self._memory_conn.row_factory = sqlite3.Row
        conn = self._conn()
        conn.execute(SCHEMA)
        conn.commit()
        if self._memory_conn is None:
            conn.close()

    def _conn(self):
        if self._memory_conn is not None:
            return self._memory_conn
        c = sqlite3.connect(self.path)
        c.row_factory = sqlite3.Row
        return c

    def record(
        self, project, model, prompt_tokens, completion_tokens, cost, latency_ms, status_code
    ):
        with self._lock, self._conn() as c:
            cur = c.execute(
                "INSERT INTO usage_events("
                "created_at,project,model,prompt_tokens,completion_tokens,"
                "total_tokens,estimated_cost,latency_ms,status_code"
                ") VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    time.time(),
                    project,
                    model,
                    prompt_tokens,
                    completion_tokens,
                    prompt_tokens + completion_tokens,
                    cost,
                    latency_ms,
                    status_code,
                ),
            )
            return cur.lastrowid

    def stats(self, project=None):
        q = (
            "SELECT COUNT(*) n, COALESCE(SUM(total_tokens),0) tokens, "
            "COALESCE(SUM(estimated_cost),0) cost, "
            "COALESCE(AVG(latency_ms),0) avg_latency FROM usage_events"
        )
        params = []
        if project:
            q += " WHERE project=?"
            params.append(project)
        with self._conn() as c:
            row = c.execute(q, params).fetchone()
        return {
            "requests": row["n"],
            "total_tokens": row["tokens"],
            "estimated_cost": row["cost"],
            "avg_latency_ms": row["avg_latency"],
        }

    def by_model(self):
        with self._conn() as c:
            rows = c.execute(
                "SELECT model, COUNT(*) requests, SUM(total_tokens) tokens, "
                "SUM(estimated_cost) cost FROM usage_events "
                "GROUP BY model ORDER BY cost DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def recent(self, limit=50):
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM usage_events ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
