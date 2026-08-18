"""批次生成循环的行为规格：writer/pipeline 注入，测分流与 checkpoint 不测 SDK。"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.batch_loop import MAX_BATCH_RETRIES, run_generation_loop
from app.driver import SessionDriver
from app.events import EventKind
from app.pipeline import ValidateOutcome, Verdict
from app.store import EventStore

CHAPTERS = [{"num": "01", "title": "入门"}, {"num": "02", "title": "进阶"}, {"num": "03", "title": "实战"}]


@pytest.fixture
def store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "loop.db")


@pytest.fixture
def driver(store: EventStore) -> SessionDriver:
    return SessionDriver(store=store)


def _prepare(store: EventStore, task_id: str = "t1", checkpoint: dict | None = None):
    store.create_task(task_id, slug="demo-course")
    store.update_task(task_id, status="locked", workspace="/tmp/course-root", checkpoint=checkpoint)


async def _noop_writer(task_id, chapters, done):
    return None


def _pipeline_returning(verdicts: list[Verdict]):
    """按调用次序回放裁决序列的 pipeline stub（返回 stub 与调用计数）。"""
    state = {"i": 0, "calls": 0}

    def fake(course_root):
        state["calls"] += 1
        v = verdicts[min(state["i"], len(verdicts) - 1)]
        state["i"] += 1
        return ValidateOutcome(
            v, 0 if v is Verdict.PASS else 1, None, "h" * 64 if v is Verdict.PASS else None
        )

    return fake, state


def test_pass_advances_and_completes(store: EventStore, driver: SessionDriver, monkeypatch):
    """全 PASS：批次推进、checkpoint 更新、任务 generated、质检事件带 ch/phase。"""
    _prepare(store)
    fake, _ = _pipeline_returning([Verdict.PASS])
    monkeypatch.setattr("app.batch_loop.run_render_validate", fake)

    asyncio.run(
        run_generation_loop("t1", store=store, driver=driver, writer=_noop_writer,
                            course_root=Path("/tmp/course-root"), chapters=CHAPTERS, batch_size=2)
    )
    task = store.get_task("t1")
    assert task["status"] == "generated"
    assert task["checkpoint"] == {"batch": 2, "chapters_done": ["01", "02", "03"]}
    qcs = store.query_events("t1", kind=EventKind.QUALITY)
    assert len(qcs) == 2  # 每批一条质检事件
    assert qcs[0].payload["ch"] == "01" and qcs[0].payload["phase"] == "phase-1"


def test_reject_retries_then_needs_human(store: EventStore, driver: SessionDriver, monkeypatch):
    """REJECT：同批重试，满三轮转人工（needs_human），坏结构不进成品。"""
    _prepare(store)
    fake, _ = _pipeline_returning([Verdict.REJECT])
    monkeypatch.setattr("app.batch_loop.run_render_validate", fake)

    writes: list[list[dict]] = []

    async def writer(task_id, chapters, done):
        writes.append(chapters)

    asyncio.run(
        run_generation_loop("t1", store=store, driver=driver, writer=writer,
                            course_root=Path("/tmp/course-root"), chapters=CHAPTERS, batch_size=3)
    )
    assert store.get_task("t1")["status"] == "needs_human"
    assert len(writes) == MAX_BATCH_RETRIES  # 打回重写直到三轮上限
    # 本批没过关：checkpoint 不推进（首批场景下列为 NULL，坏结构不进成品）
    assert not (store.get_task("t1")["checkpoint"] or {}).get("chapters_done")


def test_error_goes_human_immediately(store: EventStore, driver: SessionDriver, monkeypatch):
    """运行错误（exit 2 语义）：不重试直接转人工。"""
    _prepare(store)
    fake, _ = _pipeline_returning([Verdict.ERROR])
    monkeypatch.setattr("app.batch_loop.run_render_validate", fake)

    asyncio.run(
        run_generation_loop("t1", store=store, driver=driver, writer=_noop_writer,
                            course_root=Path("/tmp/course-root"), chapters=CHAPTERS, batch_size=3)
    )
    assert store.get_task("t1")["status"] == "needs_human"


def test_checkpoint_resume_skips_done_batches(store: EventStore, driver: SessionDriver, monkeypatch):
    """checkpoint 续跑：已完成批次不重做（workspace 当 checkpoint）。"""
    _prepare(store, checkpoint={"batch": 1, "chapters_done": ["01", "02"]})
    fake, _ = _pipeline_returning([Verdict.PASS])
    monkeypatch.setattr("app.batch_loop.run_render_validate", fake)

    wrote: list[list[dict]] = []

    async def writer(task_id, chapters, done):
        wrote.append([c["num"] for c in chapters])

    asyncio.run(
        run_generation_loop("t1", store=store, driver=driver, writer=writer,
                            course_root=Path("/tmp/course-root"), chapters=CHAPTERS, batch_size=2)
    )
    # 只写第 2 批（03 章），第 1 批（01/02）不重做
    assert wrote == [["03"]]
    assert store.get_task("t1")["checkpoint"] == {"batch": 2, "chapters_done": ["01", "02", "03"]}
