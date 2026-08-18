"""SQLite 状态库：任务表 + 事件表（标准库 sqlite3，无 ORM）。

事件表存统一事件模型的落库形态（kind + JSON payload），按任务隔离、
按 seq 保序，是实时过程页与静态回放的唯一数据底座。
任务表本票只立最小骨架（18 号票扩展持久化/恢复语义）。
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from app.events import EventKind, GenEvent

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id          TEXT PRIMARY KEY,
    slug        TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'created',
    session_id  TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     TEXT NOT NULL,
    kind        TEXT NOT NULL,
    payload     TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_events_task ON events(task_id, id);
"""


class EventStore:
    """任务与事件的 SQLite 存储。"""

    def __init__(self, db_path: Path):
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # ---- 事件 ----

    def append_events(self, task_id: str, events: list[GenEvent]) -> None:
        """批量落库（一次会话消息的产物一个事务写完）。"""
        rows = [
            (task_id, e.kind.value, json.dumps(e.payload, ensure_ascii=False))
            for e in events
        ]
        with self._conn:
            self._conn.executemany(
                "INSERT INTO events (task_id, kind, payload) VALUES (?, ?, ?)", rows
            )

    def query_events(
        self, task_id: str, kind: EventKind | None = None
    ) -> list[GenEvent]:
        """按任务读回事件（写入顺序），可按 kind 过滤。"""
        sql = "SELECT kind, payload FROM events WHERE task_id = ?"
        params: list[Any] = [task_id]
        if kind is not None:
            sql += " AND kind = ?"
            params.append(kind.value)
        sql += " ORDER BY id"
        return [
            GenEvent(EventKind(row["kind"]), json.loads(row["payload"]))
            for row in self._conn.execute(sql, params)
        ]

    # ---- 任务 ----

    def create_task(self, task_id: str, *, slug: str) -> None:
        """建一条任务记录（幂等：重复建同 id 直接忽略）。"""
        with self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO tasks (id, slug) VALUES (?, ?)",
                (task_id, slug),
            )

    def update_task(
        self, task_id: str, *, status: str | None = None, session_id: str | None = None
    ) -> None:
        """更新任务状态与会话 ID（session_id 是 defer/resume 续跑的凭据）。"""
        sets = ["updated_at = datetime('now')"]
        params: list[Any] = []
        if status is not None:
            sets.append("status = ?")
            params.append(status)
        if session_id is not None:
            sets.append("session_id = ?")
            params.append(session_id)
        params.append(task_id)
        with self._conn:
            self._conn.execute(f"UPDATE tasks SET {', '.join(sets)} WHERE id = ?", params)

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
        return dict(row) if row else None
