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


def test_task_persistence_fields(store: EventStore):
    """长任务生命线字段：批次 checkpoint / 质检记录 / 开课 prompt 可更新可读回。"""
    store.create_task("t1", slug="demo-course")
    store.update_task(
        "t1",
        status="running",
        session_id="sess-1",
        checkpoint={"batch": 2, "chapters_done": ["01", "02", "03", "04"]},
        quality={"phase-2": {"score": 91, "ch": "04"}},
    )
    task = store.get_task("t1")
    assert task["session_id"] == "sess-1"
    assert task["checkpoint"]["chapters_done"] == ["01", "02", "03", "04"]
    assert task["quality"]["phase-2"]["score"] == 91


def test_list_tasks_by_status(store: EventStore):
    """按状态列任务（启动扫描未完成任务的查询口）。"""
    store.create_task("running-1", slug="a")
    store.create_task("done-1", slug="b")
    store.create_task("deferred-1", slug="c")
    store.update_task("running-1", status="running")
    store.update_task("done-1", status="completed")
    store.update_task("deferred-1", status="deferred")
    unfinished = store.list_tasks(statuses=("running", "deferred"))
    assert {t["id"] for t in unfinished} == {"running-1", "deferred-1"}
    assert store.list_tasks(statuses=("completed",))[0]["id"] == "done-1"


def test_question_lifecycle(store: EventStore):
    """提问状态机：创建 open → 读回结构 → 答题落库转 answered；重复答题被拒。"""
    payload = [
        {"question": "demo 课用深色还是浅色主题？", "options": ["深色", "浅色"], "allow_free": False}
    ]
    qid = store.create_question("t1", tool_use_id="tu-1", payload=payload)
    open_q = store.open_question("t1")
    assert open_q is not None and open_q["id"] == qid
    assert open_q["status"] == "open"
    assert open_q["payload"] == payload

    assert store.answer_question(qid, answers=["深色"]) is True
    assert store.open_question("t1") is None  # 已答，无 open 问题
    answered = [q for q in store.list_questions("t1") if q["id"] == qid][0]
    assert answered["status"] == "answered"
    assert answered["answer"] == ["深色"]
    # 重复答题：状态机拒绝
    assert store.answer_question(qid, answers=["浅色"]) is False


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
