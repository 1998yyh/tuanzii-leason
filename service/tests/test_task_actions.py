"""失败任务重试与回收站：原任务证据保留、工作区清理不越界。"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.driver import SessionDriver
from app.main import create_app, purge_expired_deleted_tasks
from app.store import EventStore
from tests.token_factory import make_token

AUTH = {"Authorization": f"Bearer {make_token(sub='chief')}"}
FORM = {"topic": "失败重试课程", "gate_mode": "batch", "audience": "初学者"}


@pytest.fixture
def store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "tasks.db")


@pytest.fixture
def client(store: EventStore) -> TestClient:
    return TestClient(create_app(store=store))


def _failed_draft(store: EventStore, tmp_path: Path, task_id: str = "draft-failed") -> Path:
    workspace = tmp_path / "workspaces" / task_id
    workspace.mkdir(parents=True)
    store.create_task(task_id, slug=task_id, form_data=FORM)
    store.update_task(task_id, status="failed", workspace=str(workspace), gate_mode="batch")
    return workspace


def test_retry_failed_draft_creates_linked_fresh_attempt(
    client: TestClient,
    store: EventStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """草案失败重试复制表单到新任务，旧任务的错误证据不被覆盖。"""
    _failed_draft(store, tmp_path)

    async def _hang(self, *args, **kwargs):
        await asyncio.Event().wait()

    monkeypatch.setattr(SessionDriver, "run_session", _hang)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")

    response = client.post("/api/tasks/draft-failed/retry", headers=AUTH)

    assert response.status_code == 200
    body = response.json()
    assert body["action"] == "draft"
    retried = store.get_task(body["task_id"])
    assert retried["id"] != "draft-failed"
    assert retried["retry_of"] == "draft-failed"
    assert retried["form_data"] == FORM
    assert retried["status"] == "drafting"
    assert store.get_task("draft-failed")["status"] == "failed"


def test_trash_hides_task_until_it_is_restored(
    client: TestClient, store: EventStore, tmp_path: Path
):
    """终态任务移入回收站后默认列表隐藏，恢复时回到删除前状态。"""
    _failed_draft(store, tmp_path, "trash-me")

    trashed = client.post("/api/tasks/trash-me/trash", headers=AUTH)
    assert trashed.status_code == 200
    assert trashed.json()["status"] == "deleted"
    assert "trash-me" not in {t["id"] for t in client.get("/api/tasks", headers=AUTH).json()["tasks"]}
    assert "trash-me" in {
        t["id"]
        for t in client.get("/api/tasks?include_deleted=true", headers=AUTH).json()["tasks"]
    }

    restored = client.post("/api/tasks/trash-me/restore", headers=AUTH)
    assert restored.status_code == 200
    assert restored.json()["status"] == "failed"
    assert store.get_task("trash-me")["status"] == "failed"


def test_trash_rejects_a_task_still_running(client: TestClient, store: EventStore):
    """运行中任务不得删除，避免孤儿会话继续写入已删除工作区。"""
    store.create_task("still-running", slug="still-running", form_data=FORM)
    store.update_task("still-running", status="drafting")

    listed = client.get("/api/tasks", headers=AUTH).json()["tasks"]
    assert next(t for t in listed if t["id"] == "still-running")["can_trash"] is False

    response = client.post("/api/tasks/still-running/trash", headers=AUTH)

    assert response.status_code == 409


def test_expired_trash_cleanup_only_removes_workspace_under_its_root(
    store: EventStore, tmp_path: Path
):
    """七天清理只能删受管工作区；数据库里的恶意/异常路径必须原样保留。"""
    root = tmp_path / "workspaces"
    safe = root / "safe"
    unsafe = tmp_path / "outside"
    safe.mkdir(parents=True)
    unsafe.mkdir()
    for task_id, workspace in (("safe", safe), ("unsafe", unsafe)):
        store.create_task(task_id, slug=task_id, form_data=FORM)
        store.update_task(task_id, status="failed", workspace=str(workspace))
        assert store.trash_task(task_id) is True

    purged = purge_expired_deleted_tasks(
        store,
        workspace_root=root,
        now=datetime.now(UTC) + timedelta(days=8),
    )

    assert purged == ["safe"]
    assert not safe.exists()
    assert unsafe.exists()
    assert store.get_task("safe") is None
    assert store.get_task("unsafe") is not None
