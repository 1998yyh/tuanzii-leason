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
from app.store import DEFAULT_DB_PATH, EventStore

# 过程页等静态壳的存放处（页面壳公开、数据全走 JWT API）
PAGES_DIR = Path(__file__).resolve().parent / "pages"

# 任务终态：SSE 推完全部事件后关流（20/21 号票扩展更多状态时同步维护）。
# 前端不自带词表——回放 JSON 的 terminal 字段与 SSE end 帧都以这里为唯一真相源。
TERMINAL_STATUSES = {"session_done", "completed", "failed"}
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

    @protected.get("/api/tasks/{task_id}/events/stream")
    async def task_events_stream(task_id: str) -> StreamingResponse:
        """SSE 实时流：先推全部历史，再轮询增量；任务转终态后推 end 关流。"""
        if store.get_task(task_id) is None:
            raise HTTPException(status_code=404, detail="任务不存在")

        async def pump():
            last_seq = 0
            while True:
                for e in store.query_events(task_id, after_seq=last_seq):
                    last_seq = e.seq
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
                await asyncio.sleep(SSE_POLL_SECONDS)

        return StreamingResponse(pump(), media_type="text/event-stream")

    return app
