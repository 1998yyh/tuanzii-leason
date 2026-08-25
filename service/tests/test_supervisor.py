"""启动扫描调度的行为规格：注入 fake resume_runner，测扫描决策不测 SDK。"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.driver import SessionDriver
from app.store import EventStore
from app.prompts import RESUME_FALLBACK_PROMPT
from app.supervisor import scan_and_dispatch


@pytest.fixture
def store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "sup.db")


@pytest.fixture
def driver(store: EventStore) -> SessionDriver:
    return SessionDriver(store=store)


def _dispatch(store, driver, fake_run):
    """跑一次扫描并把后台任务收尾（不依赖事件循环时序）。"""
    resumed: list[str] = []

    async def scenario():
        result = await scan_and_dispatch(store, driver, resume_runner=fake_run)
        # 等后台任务真正跑完（避免 fire-and-forget 时序耦合）
        from app.supervisor import _background

        if _background:
            await asyncio.gather(*_background, return_exceptions=True)
        return result

    resumed = asyncio.run(scenario())
    return resumed


def test_scan_resumes_running_with_session(store: EventStore, driver: SessionDriver):
    """running 且有 session_id+workspace：交给 resume_runner（带原 prompt/工作区）。"""
    store.create_task("t1", slug="a")
    store.update_task(
        "t1",
        status="running",
        session_id="sess-1",
        prompt="原开课指令",
        workspace="/tmp/ws-1",
    )
    calls: list[tuple] = []

    async def fake_run(task_id, prompt, workspace, session_id):
        calls.append((task_id, prompt, workspace, session_id))

    assert _dispatch(store, driver, fake_run) == ["t1"]
    assert calls == [("t1", "原开课指令", Path("/tmp/ws-1"), "sess-1")]


def test_scan_fails_running_without_credentials(store: EventStore, driver: SessionDriver):
    """running 但无 session_id（崩在 init 前）：落 failed，不留幽灵任务。"""
    store.create_task("t2", slug="b")
    store.update_task("t2", status="running")

    async def fake_run(*args):
        raise AssertionError("无凭据不应 resume")

    assert _dispatch(store, driver, fake_run) == []
    assert store.get_task("t2")["status"] == "failed"


def test_scan_ignores_deferred_and_terminal(store: EventStore, driver: SessionDriver):
    """deferred（等站长审核）与终态任务：不自动动。"""
    store.create_task("t3", slug="c")
    store.create_task("t4", slug="d")
    store.update_task("t3", status="deferred", session_id="s", workspace="/tmp/w")
    store.update_task("t4", status="completed", session_id="s2", workspace="/tmp/w2")

    async def fake_run(*args):
        raise AssertionError("deferred/终态不应被 resume")

    assert _dispatch(store, driver, fake_run) == []
    assert store.get_task("t3")["status"] == "deferred"  # 保持不动


def test_resume_fallback_prompt(store: EventStore, driver: SessionDriver, tmp_path: Path):
    """没存 prompt 的老任务 resume：用兜底指令。"""
    store.create_task("t5", slug="e")
    store.update_task(
        "t5", status="running", session_id="s", workspace=str(tmp_path / "w")
    )
    calls: list[str] = []

    async def fake_run(task_id, prompt, workspace, session_id):
        calls.append(prompt)

    _dispatch(store, driver, fake_run)
    assert calls == [RESUME_FALLBACK_PROMPT]


def test_guard_marks_failed_on_runner_crash(store: EventStore, driver: SessionDriver, tmp_path: Path):
    """resume_runner 崩溃：兜底落 failed（不留幽灵 running 卡 SSE）。"""
    store.create_task("t6", slug="f")
    store.update_task(
        "t6", status="running", session_id="s", workspace=str(tmp_path / "w2")
    )

    async def crashing_run(*args):
        raise RuntimeError("SDK 炸了")

    _dispatch(store, driver, crashing_run)
    assert store.get_task("t6")["status"] == "failed"
