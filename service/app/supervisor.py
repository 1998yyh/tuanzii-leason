"""启动扫描：服务崩溃/重启后未完成任务自动续命。

- running 且有 session_id+workspace：凭 session_id 自动 resume 续跑（4-8h 的课
  不再占用一个必须活着的进程；会话 JSONL 在磁盘，resume 重放原上下文）
- running 但缺 session_id 或 workspace：无从 resume（崩在 init 前 / 旧数据），
  落 failed 人工重开，不留幽灵 running 卡住 SSE
- deferred：批次挂起等站长审核（21 号票接验收流的 resume 入口），不自动动
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.driver import SessionDriver
from app.store import EventStore

# resume 续跑时的兜底指令（任务表存了开课 prompt 则用原 prompt）
RESUME_FALLBACK_PROMPT = "继续刚才的任务。"

ResumeRunner = Callable[[str, str, Path, str], Awaitable[None]]

# 后台 resume 任务的强引用集合：asyncio 只持弱引用，不持会被 GC 中途回收
_background: set[asyncio.Task] = set()


def hold_background(task: asyncio.Task) -> None:
    """公开的强引用登记口（main 里的 draft 收敛等后台任务走此机制）。"""
    _background.add(task)
    task.add_done_callback(_background.discard)


async def scan_and_dispatch(
    store: EventStore,
    driver: SessionDriver,
    *,
    resume_runner: ResumeRunner | None = None,
) -> list[str]:
    """扫描未完成任务并调度：可恢复的交给 resume_runner（默认真跑 SDK），
    返回被自动 resume 的任务 id 列表（启动日志/演练断言用）。"""
    resumed: list[str] = []
    run = resume_runner or _make_real_runner(driver)
    for task in store.list_tasks(statuses=("running", "generating")):
        task_id: str = task["id"]
        if task["status"] == "generating":
            # 生成循环中断（服务崩溃/重启）：循环引擎从 checkpoint 重入续跑
            resumed.append(task_id)

            async def _regen(tid: str = task_id) -> None:
                from app.batch_loop import resume_generation

                try:
                    await resume_generation(tid, store=store, driver=driver)
                except Exception as e:
                    print(f"❌ 任务 {tid} 生成循环续跑失败：{e}")
                    store.update_task(tid, status="failed")

            hold_background(asyncio.create_task(_regen()))
            continue
        session_id = task.get("session_id")
        workspace = task.get("workspace")
        if not session_id or not workspace:
            store.update_task(task_id, status="failed")
            continue
        ws = Path(workspace)
        driver.prepare_workspace(ws)
        prompt = task.get("prompt") or RESUME_FALLBACK_PROMPT
        bg = asyncio.create_task(_guard(run, task_id, prompt, ws, session_id, store))
        _background.add(bg)
        bg.add_done_callback(_background.discard)
        resumed.append(task_id)
    return resumed


async def _guard(
    run: ResumeRunner,
    task_id: str,
    prompt: str,
    workspace: Path,
    session_id: str,
    store: EventStore,
) -> None:
    """包一层兜底：resume 崩了也落终态并打日志（诊断信息进 journald），不留幽灵。"""
    try:
        await run(task_id, prompt, workspace, session_id)
    except Exception as e:
        print(f"❌ 任务 {task_id} 自动 resume 失败，已落 failed：{e}")
        store.update_task(task_id, status="failed")


def _make_real_runner(driver: SessionDriver) -> ResumeRunner:
    """生产 runner：真调 SDK resume 续跑。"""

    async def run(task_id: str, prompt: str, workspace: Path, session_id: str) -> None:
        await driver.run_session(
            task_id, prompt, cwd=workspace, resume_session_id=session_id
        )

    return run
