"""QuestionBroker 挂起/唤醒信号的行为规格（纯 asyncio，不碰 SDK）。"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.questions import QuestionBroker
from app.store import EventStore


@pytest.fixture
def store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "q.db")


def test_broker_suspends_until_answer(store: EventStore):
    """挂起语义：无答案时 wait_for_answer 不返回；submit 后唤醒并可取走答案。"""
    broker = QuestionBroker(store)
    store.create_task("t1", slug="demo")
    qid = store.create_question(
        "t1", tool_use_id="tu-1", payload=[{"question": "q", "options": ["a", "b"]}]
    )

    async def scenario() -> None:
        waiting = asyncio.create_task(broker.wait_for_answer(qid))
        await asyncio.sleep(0.05)
        assert not waiting.done(), "无人答题时必须保持挂起"
        assert broker.submit_answer("t1", qid, ["a"]) is True
        await asyncio.wait_for(waiting, timeout=1)
        assert broker.take_answers(qid) == ["a"]
        assert broker.take_answers(qid) == []  # 答案一次性取走

    asyncio.run(scenario())


def test_broker_submit_rejects_stale(store: EventStore):
    """已答/不存在的提问：submit 返回 False（API 层转 409/404）。"""
    broker = QuestionBroker(store)
    store.create_task("t1", slug="demo")
    qid = store.create_question("t1", tool_use_id="tu", payload=[])
    assert broker.submit_answer("t1", qid, ["x"]) is True
    assert broker.submit_answer("t1", qid, ["y"]) is False  # 已答
    assert broker.submit_answer("t1", 999, ["z"]) is False  # 不存在


def test_build_answer_map_official_shape():
    """答案数组 → 官方注入映射：{问题文本: label}；缺答补空串不丢题；多选保数组。"""
    from app.driver import build_answer_map

    questions = [
        {"question": "主题深浅？", "options": [{"label": "深色"}, {"label": "浅色"}]},
        {"question": "包含哪些章？", "multiSelect": True},
        {"question": "自由发挥？"},
    ]
    result = build_answer_map(questions, ["深色", ["第1章", "第2章"]])
    assert result == {
        "主题深浅？": "深色",
        "包含哪些章？": ["第1章", "第2章"],   # 多选保持数组
        "自由发挥？": "",                      # 缺答补空串（不静默丢题）
    }
