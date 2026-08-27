"""过程页 API：SSE 实时流与回放 JSON（JWT 护门之后，对齐 12 号票的护门）。"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.driver import SessionDriver
from app.events import EventKind, GenEvent
from app.main import create_app, ensure_draft_files_ready
from app.store import EventStore
from tests.token_factory import make_token

AUTH = {"Authorization": f"Bearer {make_token(sub='chief')}"}


@pytest.fixture
def store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "proc.db")


@pytest.fixture
def client(store: EventStore) -> TestClient:
    return TestClient(create_app(store=store))


def _seed(store: EventStore, task_id: str, *, status: str, n_events: int = 3) -> None:
    store.create_task(task_id, slug="demo-course")
    store.append_events(
        task_id,
        [
            GenEvent(
                EventKind.TEXT,
                {"text": f"事件{i}", "ch": "01", "phase": "写正文"},
            )
            for i in range(n_events)
        ],
    )
    store.update_task(task_id, status=status)


def test_events_json_requires_token(client: TestClient):
    """未登录：过程数据 401（页面壳公开但数据全在护门后）。"""
    assert client.get("/api/tasks/t1/events").status_code == 401


def test_events_json_returns_history(client: TestClient, store: EventStore):
    """回放 JSON：按 seq 保序返回，任务状态 + 终态判定随行（terminal 为唯一真相源）。"""
    _seed(store, "t1", status="completed")
    resp = client.get("/api/tasks/t1/events", headers=AUTH)
    assert resp.status_code == 200
    body = resp.json()
    assert body["task"]["status"] == "completed"
    assert body["terminal"] is True
    seqs = [e["seq"] for e in body["events"]]
    assert seqs == sorted(seqs) and len(seqs) == 3
    assert body["events"][0]["kind"] == "text"
    assert body["events"][0]["payload"]["ch"] == "01"


def test_events_json_running_task_not_terminal(client: TestClient, store: EventStore):
    """运行中任务：terminal=false（前端据此订阅实时流）。"""
    _seed(store, "t2", status="running")
    body = client.get("/api/tasks/t2/events", headers=AUTH).json()
    assert body["terminal"] is False


def test_events_404_for_missing_task(client: TestClient):
    """任务不存在：JSON 与 SSE 都 404（SSE 不对幽灵任务无限轮询）。"""
    assert client.get("/api/tasks/ghost/events", headers=AUTH).status_code == 404
    assert client.get("/api/tasks/ghost/events/stream", headers=AUTH).status_code == 404


def test_questions_flow(client: TestClient, store: EventStore):
    """提问 API：列表/答题全在护门后；答题流转状态，重复答 409。"""
    store.create_task("t1", slug="demo")
    qid = store.create_question(
        "t1",
        tool_use_id="tu-1",
        payload=[{"question": "主题深浅？", "options": ["深色", "浅色"], "allow_free": False}],
    )
    # 401 护门
    assert client.get("/api/tasks/t1/questions").status_code == 401
    # 列表带 open 标记
    body = client.get("/api/tasks/t1/questions", headers=AUTH).json()
    assert body["open"]["id"] == qid
    # 答题 → answered
    resp = client.post(
        f"/api/tasks/t1/questions/{qid}/answer", headers=AUTH, json={"answers": ["深色"]}
    )
    assert resp.status_code == 200
    body = client.get("/api/tasks/t1/questions", headers=AUTH).json()
    assert body["open"] is None
    assert body["questions"][-1]["answer"] == ["深色"]
    # 重复答题 → 409
    assert (
        client.post(
            f"/api/tasks/t1/questions/{qid}/answer", headers=AUTH, json={"answers": ["浅色"]}
        ).status_code
        == 409
    )


def test_answer_missing_question_404(client: TestClient, store: EventStore):
    """答题目标不存在：404。"""
    store.create_task("t1", slug="demo")
    assert (
        client.post(
            "/api/tasks/t1/questions/999/answer", headers=AUTH, json={"answers": []}
        ).status_code
        == 404
    )


# ---- 开课表单与任务定义锁定（19 号票） ----

DRAFT_FORM = {
    "topic": "从零玩转 SQLite",
    "gate_mode": "batch",  # 测试锁定不点火生成循环（auto 会后台跑真 SDK）
    "audience": "有编程基础的初中级开发者",
    "goals": "能独立设计并调优 SQLite 应用",
    "duration": "16 章",
    "char_threshold": "8000 有效字符/章",
    "deliverable": "Markdown 课时 + 可运行示例",
    "publish_permission": "站长确认后发布",
    "stop_conditions": "连续三轮 blocker 转人工",
}


def test_draft_task_flow(
    client: TestClient,
    store: EventStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """draft 任务：建（drafting）→ 收敛完成 → 编辑保存 → 锁定点火（generating）。
    会话挂起桩让所有后台会话停在点火前——状态在测试窗口内稳定（不碰真 SDK）。"""
    async def _hang(self, *a, **k):
        await asyncio.Event().wait()

    monkeypatch.setattr(SessionDriver, "run_session", _hang)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")
    resp = client.post("/api/tasks/draft", headers=AUTH, json=DRAFT_FORM)
    assert resp.status_code == 200
    task_id = resp.json()["task_id"]

    # 收敛未跑完时查草案：状态 drafting（草案文件可能还没写完）
    body = client.get(f"/api/tasks/{task_id}/draft", headers=AUTH).json()
    assert body["status"] == "drafting"

    # 手动把任务推到收敛完成（离线测试不等真 SDK）
    store.update_task(task_id, status="session_done")
    ws = store.get_task(task_id)["workspace"]

    # 在线编辑保存：整份写回工作区 workspace/ 子目录
    resp = client.put(
        f"/api/tasks/{task_id}/draft",
        headers=AUTH,
        json={"mission_md": "# 任务（编辑版）", "spec_md": "# 规格（编辑版）"},
    )
    assert resp.status_code == 200
    assert Path(ws, "workspace", "MISSION.md").read_text(encoding="utf-8") == "# 任务（编辑版）"

    # 锁定即点火（两种模式同路，21 号票断链修复）：generating 同步置位
    resp = client.post(f"/api/tasks/{task_id}/lock", headers=AUTH)
    assert resp.status_code == 200
    task = store.get_task(task_id)
    assert task["status"] == "generating"
    assert task["gate_mode"] == "batch"


def test_lock_rejects_non_ready_draft(
    client: TestClient, store: EventStore, monkeypatch: pytest.MonkeyPatch
):
    """草案未就绪（drafting 中）锁定与编辑均 409（防覆盖未完稿）。"""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")
    resp = client.post("/api/tasks/draft", headers=AUTH, json=DRAFT_FORM)
    task_id = resp.json()["task_id"]  # 还在 drafting
    assert (
        client.post(f"/api/tasks/{task_id}/lock", headers=AUTH).status_code == 409
    )
    assert (
        client.put(
            f"/api/tasks/{task_id}/draft", headers=AUTH, json={"mission_md": "抢跑"}
        ).status_code
        == 409
    )


def test_empty_draft_files_are_not_considered_ready(tmp_path: Path):
    """模型即使正常结束，未写出两份草案也不能流转为草案就绪。"""
    with pytest.raises(ValueError, match="MISSION.md.*COURSE-GENERATION-SPEC.md"):
        ensure_draft_files_ready(tmp_path)


def test_stream_requires_token(client: TestClient):
    assert client.get("/api/tasks/t1/events/stream").status_code == 401


def test_stream_terminal_task_replays_then_closes(
    client: TestClient, store: EventStore
):
    """终态任务：SSE 先推全部历史再发 end 关流（静态回放的数据通路）。"""
    _seed(store, "t1", status="completed", n_events=3)
    with client.stream(
        "GET", "/api/tasks/t1/events/stream", headers=AUTH
    ) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        text = "".join(chunk for chunk in resp.iter_text())
    data_lines = [ln for ln in text.splitlines() if ln.startswith("data: ")]
    assert len(data_lines) == 4  # 3 条历史 + end 帧
    assert "event: end" in text
    first = json.loads(data_lines[0][6:])
    assert first["kind"] == "text" and first["seq"] > 0


def test_stream_pushes_new_events_until_terminal(
    client: TestClient, store: EventStore
):
    """实时增量：流开着时落新事件 → 推送；任务转终态 → 推 end 关流。"""
    _seed(store, "t1", status="running", n_events=1)

    def late_writer():
        time.sleep(0.6)  # 等 SSE 连上并完成首轮历史推送
        store.append_events(
            "t1", [GenEvent(EventKind.QUALITY, {"errors": 0, "ch": "02", "phase": "phase-1"})]
        )
        store.update_task("t1", status="completed")

    threading.Thread(target=late_writer, daemon=True).start()
    with client.stream("GET", "/api/tasks/t1/events/stream", headers=AUTH) as resp:
        text = "".join(chunk for chunk in resp.iter_text())
    kinds = [
        json.loads(ln[6:])["kind"]
        for ln in text.splitlines()
        if ln.startswith("data: ") and '"kind"' in ln
    ]
    assert kinds == ["text", "quality"]  # 历史 1 条 + 实时新增 1 条
    assert "event: end" in text


# ---- 发布端到端 API（23 号票）：闸门前提 + 发布目标配置 ----

def test_publish_task_requires_gated(client: TestClient, store: EventStore):
    """未过闸门（非 gated）发布：409。"""
    store.create_task("t1", slug="x")
    store.update_task("t1", status="generated")
    resp = client.post("/api/tasks/t1/publish", headers=AUTH)
    assert resp.status_code == 409
    assert "未过闸门" in resp.json()["detail"]


def test_publish_requires_targets_config(
    client: TestClient, store: EventStore, monkeypatch: pytest.MonkeyPatch
):
    """发布目标（SERVICE_WEB_ROOT/SERVICE_GIT_REMOTE）未配置：409 清晰报错。"""
    monkeypatch.delenv("SERVICE_WEB_ROOT", raising=False)
    monkeypatch.delenv("SERVICE_GIT_REMOTE", raising=False)
    store.create_task("t1", slug="x")
    store.update_task("t1", status="gated")
    resp = client.post("/api/tasks/t1/publish", headers=AUTH)
    assert resp.status_code == 409
    assert "SERVICE_WEB_ROOT" in resp.json()["detail"]
