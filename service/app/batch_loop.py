"""批次生成循环（20 号票·全自动闭环的核心生产线）。

任务按批次（默认 4 章）串行推进：SDK 会话写该批章的 Markdown → 13 号票管线
渲染+校验 → 退出码三态分流（PASS 放行进下批 / REJECT 打回该批返工 / ERROR
转人工）。checkpoint 记已完成批，失败从批次头重跑而非整课重来；同批连续
三轮不过关停自动返工、转人工介入状态。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.driver import SessionDriver
from app.events import EventKind, GenEvent
from app.pipeline import ValidateOutcome, Verdict, run_render_validate
from app.store import EventStore

# 每批章数（spec：3-4 章一批，取 4）
BATCH_SIZE = 4
# 同批连续打回上限：三轮仍 blocker → 转人工（近似「同章三轮」，批≈章组）
MAX_BATCH_RETRIES = 3
# 单批写作会话的预算上限（比整课默认 600 turn / $60 紧，单批粒度兜底）
BATCH_MAX_TURNS = 80
BATCH_MAX_BUDGET_USD = 10.0

# 章节写作会话的 prompt 模板（喂任务定义 + 本批章 + 已完成上下文）
WRITE_BATCH_PROMPT = (
    "继续按工作区的 MISSION.md 与 COURSE-GENERATION-SPEC.md 生产课程。"
    "已完成章节：{done_list}（伏笔与 NOTES 已在工作区，衔接它们）。"
    "本次只写以下章节的 Markdown 文件（路径按 course.json 的 markdown 字段）：\n{chapter_list}\n"
    "每章写完自检：示例可运行、与已完成章衔接、不引入未回收伏笔。"
    "只写这些章的 md，不要动其他文件，不要写 HTML（渲染由服务端管线负责）。"
)


async def default_writer(
    driver: SessionDriver,
    task_id: str,
    course_root: Path,
    chapters: list[dict],
    done: list[str],
) -> None:
    """真 SDK 会话写一批章（事件自动落库）；失败抛 DriverError 由循环收口。"""
    prompt = WRITE_BATCH_PROMPT.format(
        done_list="、".join(done) if done else "（本批是第一批）",
        chapter_list="\n".join(
            f"- 第 {c['num']} 章：{c['title']}" for c in chapters
        ),
    )
    await driver.run_session(
        task_id,
        prompt,
        cwd=course_root,
        max_turns=BATCH_MAX_TURNS,
        max_budget_usd=BATCH_MAX_BUDGET_USD,
    )


Writer = Callable[[str, list[dict], list[str]], Awaitable[None]]


async def run_generation_loop(
    task_id: str,
    *,
    store: EventStore,
    driver: SessionDriver,
    course_root: Path,
    chapters: list[dict],
    batch_size: int = BATCH_SIZE,
    writer: Writer | None = None,
    review_after_batch: bool = False,
) -> None:
    """批次串行主循环。writer 可注入（测试）；生产默认真 SDK 会话。

    review_after_batch（逐批验收模式，21 号票）：每批 PASS 落 checkpoint 后
    任务转 deferred 挂起等站长验收（进程可退）；放行经 resume_generation
    从 checkpoint 续跑下批，打回经回退 checkpoint 重做该批（评语在 NOTES.md）。
    """
    task = store.get_task(task_id)
    checkpoint: dict[str, Any] = (task.get("checkpoint") if task else None) or {
        "batch": 0,
        "chapters_done": [],
    }
    batches = [
        chapters[i : i + batch_size] for i in range(0, len(chapters), batch_size)
    ]
    write = writer or (lambda tid, chs, done: default_writer(driver, tid, course_root, chs, done))
    store.update_task(task_id, status="generating")

    for batch_index in range(checkpoint.get("batch", 0), len(batches)):
        batch = batches[batch_index]
        retries = 0
        while True:
            await write(task_id, batch, list(checkpoint.get("chapters_done", [])))
            # 同步 subprocess 丢线程池：校验期间不冻结事件循环（SSE/health 不卡）
            outcome: ValidateOutcome = await asyncio.to_thread(
                run_render_validate, course_root
            )
            store.append_events(
                task_id,
                [
                    GenEvent(
                        EventKind.QUALITY,
                        {
                            "ch": batch[0]["num"],
                            "phase": "phase-1",
                            "verdict": outcome.verdict.value,
                            "batch": batch_index,
                            "chapters": [c["num"] for c in batch],
                            "content_hash": outcome.content_hash,
                        },
                    )
                ],
            )
            if outcome.verdict is Verdict.PASS:
                break  # 含 warning 放行进下批
            if outcome.verdict is Verdict.ERROR:
                # 运行错误不是内容问题：重试无意义，直接转人工
                store.update_task(task_id, status="needs_human")
                return
            retries += 1  # REJECT：坏结构打回该批返工
            if retries >= MAX_BATCH_RETRIES:
                store.update_task(task_id, status="needs_human")
                return
        checkpoint = {
            "batch": batch_index + 1,
            "chapters_done": checkpoint.get("chapters_done", [])
            + [c["num"] for c in batch],
        }
        store.update_task(task_id, checkpoint=checkpoint)
        if review_after_batch:
            # 逐批验收：批次过关即挂起（全批完成也等验收放行才 generated）
            store.update_task(task_id, status="deferred")
            return

    store.update_task(task_id, status="generated")


async def resume_generation(
    task_id: str, *, store: EventStore, driver: SessionDriver
) -> bool:
    """崩溃/重启后从 checkpoint 续跑生成循环（course.json 是章列表唯一来源）。

    循环引擎重入而非 resume SDK 会话：checkpoint 决定从哪批继续，写作会话
    每批本来就是一个新会话。course.json 缺失（规划没跑完）则落 failed。
    """
    task = store.get_task(task_id)
    if not task or not task.get("workspace"):
        store.update_task(task_id, status="failed")
        return False
    course_root = Path(task["workspace"])
    course_json = course_root / "course.json"
    if not course_json.is_file():
        print(f"❌ 任务 {task_id} 续跑失败：规划产物 course.json 不存在")
        store.update_task(task_id, status="failed")
        return False
    try:
        lessons = json.loads(course_json.read_text(encoding="utf-8")).get(
            "lessons", []
        )
        chapters = [
            {"num": f"{int(l['number']):02d}", "title": str(l["title"])}
            for l in lessons
        ]
    except (ValueError, KeyError, TypeError) as e:
        print(f"❌ 任务 {task_id} 续跑失败：course.json lessons 格式异常（{e}）")
        store.update_task(task_id, status="failed")
        return False
    if not chapters:
        print(f"❌ 任务 {task_id} 续跑失败：course.json 无 lessons")
        store.update_task(task_id, status="failed")
        return False
    # 逐批验收模式（21 号票）：每批过关挂起等站长，模式跟着任务走
    review = bool(task.get("gate_mode") == "batch")
    await run_generation_loop(
        task_id,
        store=store,
        driver=driver,
        course_root=course_root,
        chapters=chapters,
        review_after_batch=review,
    )
    return True


def reject_batch(task_id: str, *, store: EventStore, comment: str) -> dict | None:
    """打回当前待验收批（21 号票）：评语追加 NOTES.md + checkpoint 回退一批。

    返回回退后的 checkpoint；无待验收批（checkpoint 空）返回 None。
    评语写 NOTES.md 是「下批读得到」的通道：writer prompt 指示衔接 NOTES。
    """
    task = store.get_task(task_id)
    if not task or not task.get("workspace"):
        return None
    ckpt = task.get("checkpoint") or {}
    batch_n = ckpt.get("batch", 0)
    if batch_n <= 0:
        return None
    course_root = Path(task["workspace"])
    try:
        lessons = json.loads(
            (course_root / "course.json").read_text(encoding="utf-8")
        ).get("lessons", [])
        all_nums = [f"{int(l['number']):02d}" for l in lessons]
    except (OSError, ValueError, KeyError, TypeError):
        all_nums = list(ckpt.get("chapters_done", []))
    # 回退一批：已完成章截到上一批末尾（按全局章序）
    done_nums = all_nums[: (batch_n - 1) * BATCH_SIZE]
    rolled_back = {
        "batch": batch_n - 1,
        "chapters_done": done_nums,
    }
    store.update_task(task_id, checkpoint=rolled_back)
    notes = course_root / "workspace" / "NOTES.md"
    notes.parent.mkdir(parents=True, exist_ok=True)
    stamp = f"\n\n## 站长验收打回（第 {batch_n} 批）\n\n{comment.strip()}\n"
    with notes.open("a", encoding="utf-8") as f:
        f.write(stamp)
    return rolled_back
