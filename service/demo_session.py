#!/usr/bin/env python3
"""端到端演示：最小 SDK 会话——agent 读 teach-yourself-skill 后汇报就绪。

产物：事件按四类落 SQLite，收尾打印各类计数与会话摘要（session_id / 花费）。
用法：cd service && .venv/bin/python demo_session.py [db路径]

前置环境变量（二选一）：
- Anthropic 正路：ANTHROPIC_API_KEY=sk-ant-xxx（默认模型）
- 兼容端点：再加 ANTHROPIC_BASE_URL（如 https://api.deepseek.com/anthropic）
  + DEMO_MODEL（如 deepseek-chat）
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from app.driver import DriverError, SessionDriver
from app.events import EventKind
from app.main import ASK_PROMPT
from app.store import EventStore

TASK_ID = "demo-1"
PROMPT = (
    "请读取 teach-yourself-skill 的 SKILL.md，然后用一句话汇报你已就绪、"
    "说清这个 skill 的用途。不要开始生成任何课程内容。"
)
# --ask：诱导一次 AskUserQuestion（17 号票挂起/注入演示，prompt 与服务 demo 路由同源）


async def main() -> int:
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("demo-events.db")
    store = EventStore(db_path)
    driver = SessionDriver(
        store=store,
        # 兼容端点场景显式注入（不从环境偷读——宿主可能带着别的中转配置）：
        # DEMO_BASE_URL 如 https://api.deepseek.com/anthropic；DEMO_MODEL 如 deepseek-chat。
        # 两者都不设则直连 Anthropic 用默认模型（spec 正路）。
        base_url=os.environ.get("DEMO_BASE_URL") or None,
        model=os.environ.get("DEMO_MODEL") or None,
    )

    # 工作区布线 + 任务建档（skill symlink 进 cwd/.claude/skills/）
    workspace = driver.prepare_workspace(Path("demo-workspace"))
    store.create_task(TASK_ID, slug="demo")
    store.update_task(TASK_ID, status="running")

    try:
        summary = await driver.run_session(
            TASK_ID,
            ASK_PROMPT if "--ask" in sys.argv else PROMPT,
            cwd=workspace,
            max_turns=16,       # 演示收紧预算（默认 600 是给整课生成的）
            max_budget_usd=0.5,
        )
    except DriverError as e:
        print(f"❌ 会话失败：{e}")
        return 1

    print("=== 事件按类统计（SQLite 落库；partial 增量帧单列，不计入内容数）===")
    for kind in EventKind:
        events = store.query_events(TASK_ID, kind=kind)
        full = [e for e in events if not e.payload.get("partial")]
        partial = len(events) - len(full)
        suffix = f"（另有增量帧 {partial} 条）" if partial else ""
        print(f"  {kind.value}: {len(full)} 条{suffix}")
    print("=== 会话摘要 ===")
    print(f"  session_id = {summary.session_id}")
    print(f"  cost_usd   = {summary.cost_usd}")
    print(f"  stop_reason= {summary.stop_reason}")
    print(f"  事件库     = {db_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
