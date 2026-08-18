"""FastAPI 应用工厂：/health 公开探活，其余端点一律走 protected 路由器（JWT 护门）。

启动走 python -m app（见 app/__main__.py），本模块只定义工厂、import 无副作用。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse

from app.auth import TokenRejected, verify_access_token
from app.config import get_jwt_secret
from app.driver import DriverError, SessionDriver, build_answer_map  # noqa: F401（build_answer_map 供测试消费）
from app.questions import QuestionBroker
from app.store import DEFAULT_DB_PATH, EventStore
from app.supervisor import scan_and_dispatch

# 诱导 AskUserQuestion 的测试 prompt（17 号票端到端演示，demo 路由与 demo 脚本共用）
ASK_PROMPT = (
    "请立即使用 AskUserQuestion 工具问我一个问题：demo 课程示例代码用深色还是浅色主题"
    "（两个选项：深色 / 浅色）。等站长在网页上回答后，复述站长选择的主题，"
    "然后用一句话结束。不要做其他任何事。"
)

# 过程页等静态壳的存放处（页面壳公开、数据全走 JWT API）
PAGES_DIR = Path(__file__).resolve().parent / "pages"

# 任务终态：SSE 推完全部事件后关流（20/21 号票扩展更多状态时同步维护）。
# deferred 也是「本阶段结束」——挂起等站长审核可能几小时，SSE 应关流（页面回放态）。
# 前端不自带词表——回放 JSON 的 terminal 字段与 SSE end 帧都以这里为唯一真相源。
TERMINAL_STATUSES = {"session_done", "completed", "failed", "deferred"}
# SSE 轮询间隔（秒）：单进程自用，0.5s 的推流延迟足够「实时」
SSE_POLL_SECONDS = 0.5


def require_access_token(request: Request) -> str:
    """JWT 护门依赖：从 Authorization: Bearer 头提取 token，本地验签，失败一律 401。"""
    auth_header = request.headers.get("authorization", "")
    scheme, _, token = auth_header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="缺少 Bearer 凭证")
    try:
        return verify_access_token(token, get_jwt_secret())
    except TokenRejected as e:
        raise HTTPException(status_code=401, detail=str(e)) from e


def create_app(store: EventStore | None = None) -> FastAPI:
    """构造 FastAPI 应用；构造期就校验 JWT_SECRET，缺失直接拒启（不裸奔）。"""
    get_jwt_secret()  # 触发密钥校验：宁可启动失败，也不能带病常驻

    if store is None:
        store = EventStore(Path(DEFAULT_DB_PATH))
    app = FastAPI(title="团子课堂生成服务", version="0.1.0")
    app.state.store = store
    app.state.broker = QuestionBroker(store)

    @app.get("/health")
    def health() -> dict:
        """公开健康检查：systemd / Nginx 探活用。"""
        return {"status": "ok"}

    @app.get("/process/{task_id}", response_class=HTMLResponse)
    def process_page(task_id: str) -> HTMLResponse:
        """实时过程页壳（公开）；所有过程数据走 JWT 保护的 API，未登录只见空壳。"""
        return HTMLResponse((PAGES_DIR / "process.html").read_text(encoding="utf-8"))

    # 受保护路由器：新端点一律注册到这里（默认带 JWT 依赖）；
    # 要开公开端点必须站长明确同意（见 service/README.md），不要直接挂到 app 上。
    protected = APIRouter(dependencies=[Depends(require_access_token)])
    app.include_router(protected)

    @protected.get("/api/me")
    def me(sub: str = Depends(require_access_token)) -> dict:
        """受保护示例端点：回显 token 的 sub，兼作鉴权链路自检。"""
        return {"sub": sub}

    @protected.get("/api/tasks/{task_id}/events")
    def task_events(task_id: str) -> dict:
        """回放 JSON：任务状态 + 按 seq 保序的全量事件（静态回放的数据通路）。

        terminal 字段是终态判定的唯一真相源（前端不自带词表）；任务不存在 404。
        """
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        events = [
            {"seq": e.seq, "kind": e.kind.value, "payload": e.payload}
            for e in store.query_events(task_id)
        ]
        return {
            "task": task,
            "terminal": task.get("status") in TERMINAL_STATUSES,
            "events": events,
        }

    @protected.get("/api/tasks/{task_id}/questions")
    def task_questions(task_id: str) -> dict:
        """任务提问列表 + 当前 open 挂起项（过程页右侧提问框的数据源）。"""
        if store.get_task(task_id) is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        questions = store.list_questions(task_id)
        open_q = next((q for q in questions if q["status"] == "open"), None)
        return {"questions": questions, "open": open_q}

    @protected.post("/api/tasks/{task_id}/questions/{question_id}/answer")
    def answer_question(
        task_id: str, question_id: int, body: dict, request: Request
    ) -> dict:
        """站长答题：落库 + 唤醒挂起的 can_use_tool 回调（updated_input 注入恢复）。"""
        if store.get_task(task_id) is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        exists = any(
            q["id"] == question_id for q in store.list_questions(task_id)
        )
        if not exists:
            raise HTTPException(status_code=404, detail="提问不存在")
        broker: QuestionBroker = request.app.state.broker
        answers = body.get("answers")
        if not isinstance(answers, list):
            raise HTTPException(status_code=422, detail="answers 必须是数组")
        if not broker.submit_answer(task_id, question_id, answers):
            raise HTTPException(status_code=409, detail="提问已被回答")
        return {"status": "answered", "question_id": question_id}

    @protected.post("/api/demo/ask-session")
    async def demo_ask_session(request: Request) -> dict:
        """演示/联调：起一个必触发 AskUserQuestion 的测试会话（17 号票 e2e）。

        后台任务跑 SDK 会话，挂起等答题（POST answer 唤醒），SSE 全程可观测。
        凭证：环境 ANTHROPIC_API_KEY；兼容端点场景配 DEMO_BASE_URL + DEMO_MODEL。
        同一任务未到终态时拒绝重复起（事件/提问会串台）。
        """
        import os

        task_id = "demo-ask"
        existing = store.get_task(task_id)
        if existing and existing.get("status") not in TERMINAL_STATUSES:
            raise HTTPException(status_code=409, detail="demo 会话仍在进行，先答完或等终态")
        driver = SessionDriver(
            store=store,
            broker=request.app.state.broker,
            base_url=os.environ.get("DEMO_BASE_URL") or None,
            model=os.environ.get("DEMO_MODEL") or None,
        )
        workspace = driver.prepare_workspace(Path("demo-workspace"))
        store.create_task(task_id, slug="demo-ask")
        store.update_task(
            task_id,
            status="running",
            prompt=ASK_PROMPT,
            workspace=str(workspace.resolve()),
        )

        async def run() -> None:
            try:
                await driver.run_session(
                    task_id,
                    ASK_PROMPT,
                    cwd=workspace,
                    max_turns=16,
                    max_budget_usd=0.5,
                )
            except Exception:
                # 任何失败都落终态，否则 SSE 对该任务永不关流
                store.update_task(task_id, status="failed")

        # 持引用防 GC 回收后台任务
        request.app.state.demo_task = asyncio.create_task(run())
        return {"task_id": task_id}

    @app.on_event("startup")
    async def resume_unfinished() -> None:
        """启动扫描：崩溃/重启遗留的 running 任务凭 session_id 自动 resume 续命。"""
        driver = SessionDriver(store=store, broker=app.state.broker)
        resumed = await scan_and_dispatch(store, driver)
        if resumed:
            print(f"♻️ 已自动恢复 {len(resumed)} 个未完成任务：{', '.join(resumed)}")

    @protected.get("/api/tasks/{task_id}/events/stream")
    async def task_events_stream(task_id: str) -> StreamingResponse:
        """SSE 实时流：先推全部历史，再轮询增量；任务转终态后推 end 关流。"""
        if store.get_task(task_id) is None:
            raise HTTPException(status_code=404, detail="任务不存在")

        async def pump():
            last_seq = 0
            while True:
                pushed = False
                for e in store.query_events(task_id, after_seq=last_seq):
                    last_seq = e.seq
                    pushed = True
                    message = json.dumps(
                        {"seq": e.seq, "kind": e.kind.value, "payload": e.payload},
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                    yield f"data: {message}\n\n"
                task = store.get_task(task_id)
                if task and task.get("status") in TERMINAL_STATUSES:
                    status = task["status"]
                    yield f'event: end\ndata: {{"status": "{status}"}}\n\n'
                    return
                if not pushed:
                    # SSE 注释帧心跳：挂起等答题可能长时间无事件，
                    # 公网 Nginx 反代 proxy_read_timeout 静默超时会掐流
                    yield ": ping\n\n"
                await asyncio.sleep(SSE_POLL_SECONDS)

        return StreamingResponse(pump(), media_type="text/event-stream")

    return app
