"""SQLite 事件与任务存储的行为规格（tmp 数据库文件，测完即弃）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.events import EventKind, GenEvent
from app.store import EventStore


@pytest.fixture
def store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "gen.db")


def test_append_and_query_events_roundtrip(store: EventStore):
    """事件落库 → 按序读回，payload 与 kind 保真。"""
    task_id = "task-1"
    store.append_events(
        task_id,
        [
            GenEvent(EventKind.THINKING, {"text": "先规划"}),
            GenEvent(EventKind.TOOL, {"id": "t1", "name": "Read", "input": {}}),
            GenEvent(EventKind.TEXT, {"text": "开写"}),
        ],
    )
    events = store.query_events(task_id)
    assert [e.kind for e in events] == [
        EventKind.THINKING,
        EventKind.TOOL,
        EventKind.TEXT,
    ]
    assert events[0].payload == {"text": "先规划"}


def test_query_filter_by_kind(store: EventStore):
    """按 kind 过滤（过程页「思考/工具/质检/正文」过滤维度的数据底座）。"""
    store.append_events(
        "t",
        [
            GenEvent(EventKind.TEXT, {"text": "a"}),
            GenEvent(EventKind.TOOL, {"name": "Bash"}),
            GenEvent(EventKind.TEXT, {"text": "b"}),
            GenEvent(EventKind.QUALITY, {"errors": 0}),
        ],
    )
    texts = store.query_events("t", kind=EventKind.TEXT)
    assert [e.payload["text"] for e in texts] == ["a", "b"]


def test_events_isolated_per_task(store: EventStore):
    """任务之间事件隔离（多课并存时互不串）。"""
    store.append_events("t1", [GenEvent(EventKind.TEXT, {"text": "任务一"})])
    store.append_events("t2", [GenEvent(EventKind.TEXT, {"text": "任务二"})])
    assert [e.payload["text"] for e in store.query_events("t1")] == ["任务一"]
    assert store.query_events("no-such") == []


def test_task_lifecycle(store: EventStore):
    """任务记录：创建 → 状态/会话 ID 更新 → 读回。"""
    store.create_task("t1", slug="demo-course")
    store.update_task("t1", status="running", session_id="sess-abc")
    task = store.get_task("t1")
    assert task["slug"] == "demo-course"
    assert task["status"] == "running"
    assert task["session_id"] == "sess-abc"


def test_query_events_seq_and_after_seq(store: EventStore):
    """事件带库内 seq（全局自增）回传；after_seq 增量查询（SSE 轮询的消费口）。"""
    store.append_events(
        "t1",
        [
            GenEvent(EventKind.TEXT, {"text": "一"}),
            GenEvent(EventKind.TOOL, {"name": "Read"}),
        ],
    )
    events = store.query_events("t1")
    assert [e.seq for e in events] == sorted(e.seq for e in events)
    assert events[0].seq != events[1].seq
    # 增量：只要第一条之后的新事件
    tail = store.query_events("t1", after_seq=events[0].seq)
    assert [e.payload["name"] for e in tail] == ["Read"]
