#!/usr/bin/env python3
"""样例事件源：造一个多章多阶段的样例任务，驱动过程页 UI 验证（真数据 20/21 接）。

用法（在 service/ 下）：
  .venv/bin/python seed_sample_events.py            # 一次性灌入（验证回放）
  .venv/bin/python seed_sample_events.py --live     # 逐条延迟落库（验证实时 SSE）
收尾把任务置为 running（--live 下先 running，灌完置 completed 可看回放）。
同时用服务 JWT_SECRET 现签一个 access token 打印，贴进过程页即可进入。
"""

from __future__ import annotations

import asyncio
import os
import sys
import time

import jwt

from app.events import EventKind, GenEvent
from app.store import DEFAULT_DB_PATH, EventStore

TASK_ID = "sample-demo"

# 样例课程：4 章 × 六阶段推进；事件 payload 带 ch / phase 元数据（过程页泳道的消费约定）
CHAPTERS = [
    ("01", "课程全景"),
    ("02", "核心概念"),
    ("03", "动手实战"),
    ("04", "调优与排坑"),
]


def sample_events() -> list[GenEvent]:
    """造一批覆盖四类事件 + 六阶段的样例（第 3 章停在 phase-1 展示「进行中」态势）。"""
    out: list[GenEvent] = []
    for ch, title in CHAPTERS[:2]:  # 前两章全阶段跑完
        out.append(GenEvent(EventKind.THINKING, {"ch": ch, "phase": "写正文", "text": f"规划第 {ch} 章的学习目标与伏笔链……"}))
        # 正文增量帧样例（partial 打字机路径的 sanctioned 样例；--live 下可见逐条长出）
        out.append(GenEvent(EventKind.TEXT, {"ch": ch, "phase": "写正文", "text": f"{title}：先", "partial": True}))
        out.append(GenEvent(EventKind.TEXT, {"ch": ch, "phase": "写正文", "text": "从一个翻车现场切入，", "partial": True}))
        out.append(GenEvent(EventKind.TEXT, {"ch": ch, "phase": "写正文", "text": f"{title}：先从一个翻车现场切入，建立直觉再上定义……"}))
        out.append(GenEvent(EventKind.TOOL, {"ch": ch, "phase": "代码实测", "id": f"t-{ch}-run", "name": "Bash", "input": {"command": f"python3 examples/ch{ch}/demo.py"}}))
        out.append(GenEvent(EventKind.THINKING, {"ch": ch, "phase": "Humanizer", "text": "破折号密度偏高，收紧为口语节奏……"}))
        out.append(GenEvent(EventKind.QUALITY, {"ch": ch, "phase": "phase-1", "errors": 0, "warnings": 1}))
        out.append(GenEvent(EventKind.QUALITY, {"ch": ch, "phase": "phase-2", "score": "91 / 100 · ready",
                                                "dims": [["事实准确", "A"], ["教学有效", "A"], ["深度节奏", "B+"],
                                                         ["语言质量", "A"], ["结构完整", "A"], ["代码可运行", "A"]]}))
        out.append(GenEvent(EventKind.QUALITY, {"ch": ch, "phase": "phase-3", "passed": True}))
    # 第 3 章进行中（跑到 phase-1 停住）
    out.append(GenEvent(EventKind.THINKING, {"ch": "03", "phase": "写正文", "text": "第 3 章动手实战要选一个够小又能跑通全链路的项目……"}))
    out.append(GenEvent(EventKind.TEXT, {"ch": "03", "phase": "写正文", "text": "从零搭一个最小可用的示例项目，每步先跑通再解释……"}))
    out.append(GenEvent(EventKind.TOOL, {"ch": "03", "phase": "代码实测", "id": "t-03-run", "name": "Bash", "input": {"command": "python3 examples/ch03/build.py"}}))
    out.append(GenEvent(EventKind.QUALITY, {"ch": "03", "phase": "phase-1", "errors": 0, "warnings": 0}))
    return out


def print_token() -> None:
    """用服务 JWT_SECRET 现签 access token（样例体验用；真 token 走 tuanzi-server-base 登录）。"""
    secret = os.environ.get("JWT_SECRET")
    if not secret:
        print("（JWT_SECRET 未设置，跳过打印体验 token）")
        return
    token = jwt.encode(
        {"sub": "chief", "type": "access", "exp": int(time.time()) + 7200},
        secret,
        algorithm="HS256",
    )
    print(f"体验 token（贴进过程页）：{token}")


async def main() -> int:
    live = "--live" in sys.argv
    store = EventStore(DEFAULT_DB_PATH)
    store.create_task(TASK_ID, slug="sample-course")
    events = sample_events()
    if not live:
        store.append_events(TASK_ID, events)
        store.update_task(TASK_ID, status="completed")
        print(f"✅ 一次性灌入 {len(events)} 条事件，任务置 completed（回放模式可看）")
    else:
        store.update_task(TASK_ID, status="running")
        for e in events:
            await asyncio.sleep(0.25)
            store.append_events(TASK_ID, [e])
        await asyncio.sleep(0.5)
        store.update_task(TASK_ID, status="completed")
        print(f"✅ 逐条灌入 {len(events)} 条（每 0.25s 一条），任务已置 completed")
    print_token()
    print(f"过程页：http://127.0.0.1:9100/process/{TASK_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
