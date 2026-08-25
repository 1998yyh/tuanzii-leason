"""锁定点火（21 号票断链修复）：两种 gate_mode 锁定即点火。

前科：lock 端点只在 gate_mode == "auto" 时点火，batch 锁定后停 locked
永无触发器（过程页无点火按钮、supervisor 不收 locked 终态）。修复后
两种模式同路：锁定即 generating + 后台规划会话点火，批后是否 defer
由 batch_loop 按 gate_mode 自己决定。
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.driver import SessionDriver
from app.main import create_app
from app.store import EventStore
from tests.token_factory import make_token


@pytest.fixture
def store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "test.db")


@pytest.fixture
def client(store: EventStore) -> TestClient:
    return TestClient(create_app(store))


@pytest.fixture
def hang_sessions(monkeypatch: pytest.MonkeyPatch):
    """规划会话挂起桩：后台点火任务跑起来也永远挂在会话上——断言时状态
    必须停在 generating（真跑会因测试环境无 SDK 凭证落 failed，断言就不稳）。"""

    async def hang(self, *a, **k):
        await asyncio.Event().wait()

    monkeypatch.setattr(SessionDriver, "run_session", hang)


def _auth() -> dict:
    return {"Authorization": f"Bearer {make_token()}"}


def _plant_task(
    store: EventStore, tmp_path: Path, gate_mode: str, status: str = "session_done"
) -> str:
    """种一个带工作区、指定模式/状态的任务（草案就绪可直接锁定）。"""
    tid = f"t-{gate_mode}-{status}"
    ws = tmp_path / f"ws-{tid}"
    ws.mkdir()
    store.create_task(tid, slug=tid)
    store.update_task(tid, status=status, workspace=str(ws), gate_mode=gate_mode)
    return tid


def test_lock_batch_mode_ignites(
    client: TestClient, store: EventStore, tmp_path: Path, hang_sessions
):
    """batch 模式锁定即点火（批后 defer 是循环自己的事）：locked → generating。"""
    tid = _plant_task(store, tmp_path, "batch")
    resp = client.post(f"/api/tasks/{tid}/lock", headers=_auth())
    assert resp.status_code == 200
    assert resp.json()["gate_mode"] == "batch"
    assert store.get_task(tid)["status"] == "generating"


def test_lock_auto_mode_ignites(
    client: TestClient, store: EventStore, tmp_path: Path, hang_sessions
):
    """auto 模式回归：锁定即点火行为不变。"""
    tid = _plant_task(store, tmp_path, "auto")
    resp = client.post(f"/api/tasks/{tid}/lock", headers=_auth())
    assert resp.status_code == 200
    assert store.get_task(tid)["status"] == "generating"


def test_lock_drafting_still_rejected(
    client: TestClient, store: EventStore, tmp_path: Path, hang_sessions
):
    """状态机护门不被点火改动破坏：收敛中锁定照旧 409。"""
    tid = _plant_task(store, tmp_path, "batch", status="drafting")
    resp = client.post(f"/api/tasks/{tid}/lock", headers=_auth())
    assert resp.status_code == 409
    assert store.get_task(tid)["status"] == "drafting"
