"""中途提问的挂起/恢复信号：driver 在 can_use_tool 回调里无限期等答案，
站长答题（HTTP POST）触发 Event 唤醒回调，答案经 updated_input 注入会话。

单进程 asyncio 内成立：driver 会话与 FastAPI 答题请求跑在同一个事件循环。
"""

from __future__ import annotations

import asyncio

from app.store import EventStore


class QuestionBroker:
    """提问挂起的进程内信号台（qid → 唤醒事件 + 答案信箱）。"""

    def __init__(self, store: EventStore):
        self._store = store
        self._events: dict[int, asyncio.Event] = {}
        self._answers: dict[int, list] = {}

    async def wait_for_answer(self, question_id: int) -> None:
        """挂起等待站长答题（can_use_tool 回调内调用，可无限期）。"""
        ev = self._events.setdefault(question_id, asyncio.Event())
        await ev.wait()

    def submit_answer(self, task_id: str, question_id: int, answers: list) -> bool:
        """站长提交答案：落库 + 唤醒挂起的回调；非 open 返回 False。

        兼容 broker 重启后 answer 事件丢失的场景：问题不在内存信号表里也照常落库
        （挂起方重启后经 defer/resume 路径恢复，18 号票接管）。
        """
        task = self._store.get_task(task_id)
        if task is None:
            return False
        ok = self._store.answer_question(question_id, answers=answers)
        if ok:
            self._answers[question_id] = answers
            ev = self._events.get(question_id)
            if ev:
                ev.set()
        return ok

    def take_answers(self, question_id: int) -> list:
        """挂起方取走答案（一次性），同时清掉唤醒事件（防长期常驻内存累积）。"""
        self._events.pop(question_id, None)
        return self._answers.pop(question_id, [])
