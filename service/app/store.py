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
    prompt      TEXT,          -- 开课指令（崩溃恢复 resume 时复用）
    workspace   TEXT,          -- 会话工作区路径（resume 续跑要在原 cwd 布线 skill）
    form_json   TEXT,          -- 原始开课表单；草案失败时可新建关联重试任务
    retry_of    TEXT,          -- 本任务重试自哪个旧任务（旧任务日志保持只读）
    gate_mode   TEXT,          -- 闸门模式：auto（全自动）/ batch（逐批验收，19 号票锁定）
    checkpoint  TEXT,          -- 批次 checkpoint（JSON：批号/已完成章）
    quality     TEXT,          -- 质检记录（JSON：各批各阶段结果）
    deleted_at  TEXT,          -- 回收站时间（UTC SQLite timestamp）；满七天才允许物理清理
    deleted_from_status TEXT,  -- 软删除前状态；恢复时原样回退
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
CREATE TABLE IF NOT EXISTS questions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     TEXT NOT NULL,
    tool_use_id TEXT NOT NULL,
    payload     TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'open',
    answer      TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
-- 站长可调配置（Agent 设置页）：key 定名空间（prompt:<NAME> = 提示词覆盖）
CREATE TABLE IF NOT EXISTS settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

# 服务默认状态库路径（相对服务工作目录 service/；测试/演示显式注入 tmp 库）
DEFAULT_DB_PATH = Path("gen.db")

# tasks 表的可迁移列（与上方 _SCHEMA 中 tasks 定义保持同步：加列两处一起改）
TASKS_MIGRATABLE_COLUMNS = (
    "prompt",
    "workspace",
    "form_json",
    "retry_of",
    "gate_mode",
    "checkpoint",
    "quality",
    "deleted_at",
    "deleted_from_status",
)


class EventStore:
    """任务与事件的 SQLite 存储。"""

    def __init__(self, db_path: Path):
        # check_same_thread=False：SSE generator 跑在事件循环线程、写入可能在
        # 别的线程。单进程自用、写频低，暂不加锁；并发写撞车时 sqlite 会抛
        # OperationalError，届时有真实并发需求再补串行化。
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._migrate_tasks_columns()
        self._conn.commit()

    def _migrate_tasks_columns(self) -> None:
        """老库缺列则补（CREATE IF NOT EXISTS 不会给已有表加列）。"""
        existing = {row["name"] for row in self._conn.execute("PRAGMA table_info(tasks)")}
        for column in TASKS_MIGRATABLE_COLUMNS:
            if column not in existing:
                self._conn.execute(f"ALTER TABLE tasks ADD COLUMN {column} TEXT")

    # ---- 事件 ----

    def append_events(self, task_id: str, events: list[GenEvent]) -> None:
        """落库（一个事务写完）；seq 是库内自增 id，读回时由 query_events 携带。"""
        with self._conn:
            self._conn.executemany(
                "INSERT INTO events (task_id, kind, payload) VALUES (?, ?, ?)",
                [
                    (task_id, e.kind.value, json.dumps(e.payload, ensure_ascii=False))
                    for e in events
                ],
            )

    def query_events(
        self, task_id: str, kind: EventKind | None = None, after_seq: int = 0
    ) -> list[GenEvent]:
        """按任务读回事件（写入顺序），可按 kind 过滤、按 seq 增量（SSE 轮询口）。"""
        sql = "SELECT id, kind, payload FROM events WHERE task_id = ? AND id > ?"
        params: list[Any] = [task_id, after_seq]
        if kind is not None:
            sql += " AND kind = ?"
            params.append(kind.value)
        sql += " ORDER BY id"
        return [
            GenEvent(EventKind(row["kind"]), json.loads(row["payload"]), seq=row["id"])
            for row in self._conn.execute(sql, params)
        ]

    # ---- 任务 ----

    def create_task(
        self,
        task_id: str,
        *,
        slug: str,
        form_data: dict[str, Any] | None = None,
        retry_of: str | None = None,
    ) -> None:
        """建一条任务记录（幂等：重复建同 id 直接忽略）。"""
        with self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO tasks (id, slug, form_json, retry_of) VALUES (?, ?, ?, ?)",
                (
                    task_id,
                    slug,
                    json.dumps(form_data, ensure_ascii=False) if form_data is not None else None,
                    retry_of,
                ),
            )

    def update_task(
        self,
        task_id: str,
        *,
        status: str | None = None,
        session_id: str | None = None,
        prompt: str | None = None,
        workspace: str | None = None,
        gate_mode: str | None = None,
        checkpoint: dict | None = None,
        quality: dict | None = None,
    ) -> None:
        """更新任务状态/会话 ID/checkpoint/质检记录（session_id 是 defer/resume 凭据）。"""
        sets = ["updated_at = datetime('now')"]
        params: list[Any] = []
        if status is not None:
            sets.append("status = ?")
            params.append(status)
        if session_id is not None:
            sets.append("session_id = ?")
            params.append(session_id)
        if gate_mode is not None:
            sets.append("gate_mode = ?")
            params.append(gate_mode)
        if workspace is not None:
            sets.append("workspace = ?")
            params.append(workspace)
        if prompt is not None:
            sets.append("prompt = ?")
            params.append(prompt)
        if checkpoint is not None:
            sets.append("checkpoint = ?")
            params.append(json.dumps(checkpoint, ensure_ascii=False))
        if quality is not None:
            sets.append("quality = ?")
            params.append(json.dumps(quality, ensure_ascii=False))
        params.append(task_id)
        with self._conn:
            self._conn.execute(f"UPDATE tasks SET {', '.join(sets)} WHERE id = ?", params)

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
        return self._task_row(row)

    def list_tasks(self, *, statuses: tuple[str, ...]) -> list[dict[str, Any]]:
        """按状态列任务（服务启动扫描未完成任务的查询口）。"""
        placeholders = ", ".join("?" for _ in statuses)
        rows = self._conn.execute(
            f"SELECT * FROM tasks WHERE status IN ({placeholders}) ORDER BY id",
            statuses,
        ).fetchall()
        return [t for t in (self._task_row(r) for r in rows) if t]

    def trash_task(self, task_id: str) -> bool:
        """软删除终态任务：保留所有证据，恢复时回到删除前状态。"""
        with self._conn:
            cur = self._conn.execute(
                "UPDATE tasks SET status = 'deleted', deleted_at = datetime('now'), "
                "deleted_from_status = status, updated_at = datetime('now') "
                "WHERE id = ? AND status != 'deleted'",
                (task_id,),
            )
            return cur.rowcount > 0

    def restore_task(self, task_id: str) -> dict[str, Any] | None:
        """从回收站恢复，按删除前状态回退；历史脏数据安全回退为 failed。"""
        with self._conn:
            cur = self._conn.execute(
                "UPDATE tasks SET status = COALESCE(NULLIF(deleted_from_status, ''), 'failed'), "
                "deleted_at = NULL, deleted_from_status = NULL, updated_at = datetime('now') "
                "WHERE id = ? AND status = 'deleted'",
                (task_id,),
            )
        return self.get_task(task_id) if cur.rowcount > 0 else None

    def list_deleted_before(self, cutoff: str) -> list[dict[str, Any]]:
        """列出超过回收期的任务；物理删除前由调用者校验工作区路径。"""
        rows = self._conn.execute(
            "SELECT * FROM tasks WHERE status = 'deleted' AND deleted_at IS NOT NULL "
            "AND deleted_at < ? ORDER BY deleted_at",
            (cutoff,),
        ).fetchall()
        return [t for t in (self._task_row(r) for r in rows) if t]

    def permanently_delete_task(self, task_id: str) -> None:
        """删除任务及其事件/提问记录；调用者必须先完成工作区的安全清理。"""
        with self._conn:
            self._conn.execute("DELETE FROM events WHERE task_id = ?", (task_id,))
            self._conn.execute("DELETE FROM questions WHERE task_id = ?", (task_id,))
            self._conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))

    @staticmethod
    def _task_row(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        task = dict(row)
        for key in ("form_json", "checkpoint", "quality"):
            if task.get(key) is not None:
                task[key.replace("_json", "_data")] = json.loads(task.pop(key))
        return task

    # ---- 中途提问（can_use_tool 挂起 → 答题注入恢复） ----

    def create_question(
        self, task_id: str, *, tool_use_id: str, payload: list[dict]
    ) -> int:
        """落一条 open 提问（题面/选项/自由文本标记），返回提问 id。"""
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO questions (task_id, tool_use_id, payload) VALUES (?, ?, ?)",
                (task_id, tool_use_id, json.dumps(payload, ensure_ascii=False)),
            )
            return int(cur.lastrowid)

    def open_question(self, task_id: str) -> dict[str, Any] | None:
        """任务当前 open 的提问（挂起中那一条；无则 None）。"""
        row = self._conn.execute(
            "SELECT * FROM questions WHERE task_id = ? AND status = 'open' "
            "ORDER BY id DESC LIMIT 1",
            (task_id,),
        ).fetchone()
        return self._question_row(row)

    def list_questions(self, task_id: str) -> list[dict[str, Any]]:
        """任务全部提问（含已答，过程页回放用）。"""
        rows = self._conn.execute(
            "SELECT * FROM questions WHERE task_id = ? ORDER BY id", (task_id,)
        ).fetchall()
        return [q for q in (self._question_row(r) for r in rows) if q]

    def answer_question(self, question_id: int, *, answers: list) -> bool:
        """答题：open → answered 并落答案；非 open（已答/不存在）返回 False。"""
        with self._conn:
            cur = self._conn.execute(
                "UPDATE questions SET status = 'answered', answer = ?, "
                "updated_at = datetime('now') "
                "WHERE id = ? AND status = 'open'",
                (json.dumps(answers, ensure_ascii=False), question_id),
            )
            return cur.rowcount > 0

    @staticmethod
    def _question_row(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        q = dict(row)
        q["payload"] = json.loads(q["payload"])
        if q["answer"] is not None:
            q["answer"] = json.loads(q["answer"])
        return q

    # ---- 站长配置（settings 表，Agent 设置页的存储底座） ----

    def get_setting(self, key: str) -> str | None:
        """读配置值；未设置返回 None（调用方回落代码默认）。"""
        row = self._conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else None

    def set_setting(self, key: str, value: str) -> None:
        """写配置（幂等 upsert）。"""
        with self._conn:
            self._conn.execute(
                "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, datetime('now')) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, "
                "updated_at = excluded.updated_at",
                (key, value),
            )

    def delete_setting(self, key: str) -> None:
        """删配置（恢复默认语义：删了调用方自然回落代码默认）。"""
        with self._conn:
            self._conn.execute("DELETE FROM settings WHERE key = ?", (key,))
