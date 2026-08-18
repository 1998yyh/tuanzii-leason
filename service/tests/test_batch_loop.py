"""批次生成循环的行为规格：writer/pipeline 注入，测分流与 checkpoint 不测 SDK。"""

from __future__ import annotations

import asyncio
import json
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


# ---- 逐批验收模式（21 号票） ----

def test_review_mode_defers_after_each_batch(store: EventStore, driver: SessionDriver, monkeypatch):
    """逐批模式：批 0 PASS 即 deferred 挂起（checkpoint 已推进），不偷跑下批。"""
    _prepare(store)
    fake, _ = _pipeline_returning([Verdict.PASS])
    monkeypatch.setattr("app.batch_loop.run_render_validate", fake)

    wrote: list[list[dict]] = []

    async def writer(task_id, chapters, done):
        wrote.append([c["num"] for c in chapters])

    asyncio.run(
        run_generation_loop("t1", store=store, driver=driver, writer=writer,
                            course_root=Path("/tmp/course-root"), chapters=CHAPTERS,
                            batch_size=2, review_after_batch=True)
    )
    assert store.get_task("t1")["status"] == "deferred"
    assert store.get_task("t1")["checkpoint"]["batch"] == 1
    assert wrote == [["01", "02"]]  # 只跑了批 0


def test_review_mode_full_course_generated(store: EventStore, driver: SessionDriver, monkeypatch):
    """逐批模式：最后一批也 defer 等验收，放行续跑后循环落 generated。"""
    _prepare(store, checkpoint={"batch": 1, "chapters_done": ["01", "02"]})
    fake, _ = _pipeline_returning([Verdict.PASS])
    monkeypatch.setattr("app.batch_loop.run_render_validate", fake)

    asyncio.run(
        run_generation_loop("t1", store=store, driver=driver, writer=_noop_writer,
                            course_root=Path("/tmp/course-root"), chapters=CHAPTERS,
                            batch_size=2, review_after_batch=True)
    )
    # 最后一批过关也挂起等站长
    assert store.get_task("t1")["status"] == "deferred"
    # 再续跑（模拟放行）：无剩余批次，循环直接落 generated
    asyncio.run(
        run_generation_loop("t1", store=store, driver=driver, writer=_noop_writer,
                            course_root=Path("/tmp/course-root"), chapters=CHAPTERS,
                            batch_size=2, review_after_batch=True)
    )
    assert store.get_task("t1")["status"] == "generated"


def test_reject_batch_rolls_back_and_notes_comment(store: EventStore, driver: SessionDriver, tmp_path: Path):
    """打回：checkpoint 回退一批 + 评语追加 NOTES.md（下批 writer 读得到）。"""
    from app.batch_loop import reject_batch

    ws = tmp_path / "course"
    (ws / "workspace").mkdir(parents=True)
    (ws / "course.json").write_text(
        json.dumps({"lessons": [{"number": i, "title": f"第{i}章"} for i in range(1, 9)]}),
        encoding="utf-8",
    )
    store.create_task("t1", slug="demo")
    store.update_task(
        "t1", status="deferred", workspace=str(ws),
        checkpoint={"batch": 2, "chapters_done": ["01", "02", "03", "04", "05", "06", "07", "08"]},
    )
    rolled = reject_batch("t1", store=store, comment="第 3 章示例缺 Windows 说明，补一段。")
    assert rolled == {"batch": 1, "chapters_done": ["01", "02", "03", "04"]}
    notes = (ws / "workspace" / "NOTES.md").read_text(encoding="utf-8")
    assert "站长验收打回（第 2 批）" in notes
    assert "Windows 说明" in notes
    # 无待验收批（checkpoint 空）打回：None
    store.create_task("t2", slug="x")
    store.update_task("t2", status="deferred", workspace=str(ws))
    assert reject_batch("t2", store=store, comment="x") is None
