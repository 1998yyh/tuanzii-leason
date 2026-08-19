"""FastAPI 应用工厂：/health 公开探活，其余端点一律走 protected 路由器（JWT 护门）。

启动走 python -m app（见 app/__main__.py），本模块只定义工厂、import 无副作用。
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse

from app.auth import TokenRejected, verify_access_token
from app.config import get_jwt_secret
from app.driver import DriverError, SessionDriver, build_answer_map  # noqa: F401（build_answer_map 供测试消费）
from app.events import EventKind, GenEvent
from app.questions import QuestionBroker
from app.store import DEFAULT_DB_PATH, EventStore
from app.supervisor import hold_background, scan_and_dispatch

# 诱导 AskUserQuestion 的测试 prompt（17 号票端到端演示，demo 路由与 demo 脚本共用）
ASK_PROMPT = (
    "请立即使用 AskUserQuestion 工具问我一个问题：demo 课程示例代码用深色还是浅色主题"
    "（两个选项：深色 / 浅色）。等站长在网页上回答后，复述站长选择的主题，"
    "然后用一句话结束。不要做其他任何事。"
)

# 开课草案收敛 prompt（19 号票）：表单要素 → workspace/ 下的任务定义两件套
# （validate-course.mjs 的必需路径检查按 skill 布局要求 workspace/ 子目录）
DRAFT_PROMPT = (
    "请读取 teach-yourself-skill 的 SKILL.md 及其任务定义相关参考，把站长在网页"
    "表单里填的开课要素收敛成两份草案文件，写到当前工作区的 workspace/ 子目录：\n"
    "1. workspace/MISSION.md（任务定义）\n"
    "2. workspace/COURSE-GENERATION-SPEC.md（课程生成规格）\n"
    "表单要素（JSON）：{form_json}\n"
    "只写这两份草案文件，不要开始生成任何课程内容。写完用一句话汇报。"
)

# 整课规划 prompt（20 号票）：锁定后产 course.json + 蓝图（章列表的唯一来源）
PLAN_PROMPT = (
    "请读当前工作区 workspace/ 下的 MISSION.md 与 COURSE-GENERATION-SPEC.md，"
    "按 MISSION 的时长要求做出整课规划，写到当前工作区：\n"
    "1. course.json——顶层课程元数据，lessons 数组列出全部章节"
    "（每章 number/title/summary/href/markdown 路径，markdown 放 lessons/ 下）；\n"
    "2. workspace/COURSE-BLUEPRINT.md（课程蓝图）。\n"
    "只做规划，不写任何章节正文。写完用一句话汇报总章数。"
)

# 开课任务的工作区根（每任务一个独立目录，互不串台）
WORKSPACES_DIR = Path("workspaces")
# skill 布局：任务定义文档放工作区的 workspace/ 子目录（validate 必需路径检查）
WORKSPACE_DOCS = "workspace"
MISSION_FILE = "MISSION.md"
SPEC_FILE = "COURSE-GENERATION-SPEC.md"
# 表单必填要素（开课方向锁定的最小集）
REQUIRED_FORM_KEYS = ("topic", "gate_mode")
VALID_GATE_MODES = ("auto", "batch")

# 过程页等静态壳的存放处（页面壳公开、数据全走 JWT API）
PAGES_DIR = Path(__file__).resolve().parent / "pages"

# 任务终态：SSE 推完全部事件后关流（20/21 号票扩展更多状态时同步维护）。
# deferred/locked 是「本阶段结束」的挂起等站长态；generated/needs_human 是
# 生成循环的两个出口（完成/转人工）。前端不自带词表——回放 JSON 的 terminal
# 字段与 SSE end 帧都以这里为唯一真相源。
TERMINAL_STATUSES = {
    "session_done",
    "completed",
    "failed",
    "deferred",
    "locked",
    "generated",
    "needs_human",
}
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

    @app.get("/", response_class=HTMLResponse)
    def home_page() -> HTMLResponse:
        """服务首页：开课入口 + 任务列表（壳公开，数据走 JWT API）。"""
        return HTMLResponse((PAGES_DIR / "home.html").read_text(encoding="utf-8"))

    # ---- 生成课预览（发布前的创作者视角；发布后的访客归宿是门户 9000） ----

    PREVIEW_MIME = {
        ".html": "text/html",
        ".css": "text/css",
        ".js": "text/javascript",
        ".json": "application/json",
    }

    @app.get("/preview/{task_id}/{file_path:path}")
    def preview_file(task_id: str, file_path: str):
        """serve 工作区里渲染好的课程文件（学生可见面白名单）。

        渲染产物（lessons/*.html）引用 ../assets/ 相对路径，浏览器规范化后
        命中本路由的 assets 分支，样式与交互完整。内部文档（workspace/、
        MISSION 等）不在白名单，预览只见学生可见面——与 build.py 净化语义一致。
        """
        from fastapi import Response

        task = store.get_task(task_id)
        if task is None or not task.get("workspace"):
            raise HTTPException(status_code=404, detail="任务不存在")
        rel = Path(file_path or "index.html")
        if rel.is_absolute() or ".." in rel.parts:
            raise HTTPException(status_code=404, detail="Not Found")
        # 白名单：课程首页 / lessons / reference / assets
        allowed = rel.name == "index.html" or (
            len(rel.parts) > 1 and rel.parts[0] in ("lessons", "reference", "assets")
        )
        if not allowed:
            raise HTTPException(status_code=404, detail="预览只开放学生可见面")
        f = Path(task["workspace"]) / rel
        if not f.is_file():
            raise HTTPException(status_code=404, detail="Not Found")
        media = PREVIEW_MIME.get(f.suffix, "application/octet-stream")
        return Response(f.read_bytes(), media_type=media)

    # ---- 登录（账号密码走 tuanzi-server-base；本地开发可开直通道） ----

    @app.post("/api/auth/login")
    async def auth_login(body: dict) -> dict:
        """账号密码登录：代理转发 tuanzi-server-base 的 POST /auth/login 换 access token。

        本服务只做本地验签（共享 JWT_SECRET），账号体系完全复用 server-base。
        """
        import os

        import httpx

        base = os.environ.get("TUANZI_AUTH_BASE", "http://127.0.0.1:3000")
        try:
            resp = await asyncio.to_thread(
                lambda: httpx.post(
                    f"{base}/auth/login",
                    json={"login": body.get("login"), "password": body.get("password")},
                    timeout=8,
                )
            )
        except httpx.HTTPError as e:
            raise HTTPException(
                status_code=502, detail=f"登录服务不可达（{base}）：{e}"
            ) from e
        if resp.status_code not in (200, 201):
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        token_value = resp.json().get("accessToken")
        if not token_value:
            raise HTTPException(status_code=502, detail="登录服务响应异常（无 accessToken）")
        return {"accessToken": token_value}

    @app.post("/api/auth/dev-token")
    def auth_dev_token() -> dict:
        """本地开发直通：现签 access token（仅 DEV_LOGIN=1 时存在，生产不配即 404）。"""
        import os
        import time

        import jwt as pyjwt

        if os.environ.get("DEV_LOGIN") != "1":
            raise HTTPException(status_code=404, detail="Not Found")
        secret = get_jwt_secret()
        token_value = pyjwt.encode(
            {"sub": "chief", "type": "access", "exp": int(time.time()) + 86400},
            secret,
            algorithm="HS256",
        )
        return {"accessToken": token_value}

    @app.get("/process/{task_id}", response_class=HTMLResponse)
    def process_page(task_id: str) -> HTMLResponse:
        """实时过程页壳（公开）；所有过程数据走 JWT 保护的 API，未登录只见空壳。"""
        return HTMLResponse((PAGES_DIR / "process.html").read_text(encoding="utf-8"))

    @app.get("/course/new", response_class=HTMLResponse)
    def course_form_page() -> HTMLResponse:
        """开课表单页壳（公开）；提交/草案/锁定全走 JWT 保护的 API。"""
        return HTMLResponse((PAGES_DIR / "course-form.html").read_text(encoding="utf-8"))

    @app.get("/review/{task_id}", response_class=HTMLResponse)
    def review_page(task_id: str) -> HTMLResponse:
        """批次验收页壳（公开）；批次报告与放行/打回全走 JWT 保护的 API。"""
        return HTMLResponse((PAGES_DIR / "review.html").read_text(encoding="utf-8"))

    @app.get("/gate/{task_id}", response_class=HTMLResponse)
    def gate_page(task_id: str) -> HTMLResponse:
        """发布闸门页壳（公开）；扫描/裁决/放行全走 JWT 保护的 API。"""
        return HTMLResponse((PAGES_DIR / "gate.html").read_text(encoding="utf-8"))

    # 受保护路由器：新端点一律注册到这里（默认带 JWT 依赖）；
    # 要开公开端点必须站长明确同意（见 service/README.md），不要直接挂到 app 上。
    protected = APIRouter(dependencies=[Depends(require_access_token)])
    app.include_router(protected)

    @protected.get("/api/me")
    def me(sub: str = Depends(require_access_token)) -> dict:
        """受保护示例端点：回显 token 的 sub，兼作鉴权链路自检。"""
        return {"sub": sub}

    @protected.get("/api/tasks")
    def list_all_tasks() -> dict:
        """全部任务列表（首页消费；状态徽标与入口路由的前端依据）。"""
        statuses = tuple(
            TERMINAL_STATUSES | {"drafting", "locked", "generating", "running"}
        )
        seen: dict[str, dict] = {}
        for t in store.list_tasks(statuses=statuses):
            seen[t["id"]] = t
        return {
            "tasks": [
                {
                    "id": t["id"],
                    "status": t["status"],
                    "gate_mode": t.get("gate_mode"),
                    "created_at": t.get("created_at"),
                }
                for t in seen.values()
            ]
        }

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
        driver = _make_draft_driver(request)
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

    # ---- 开课表单与任务定义锁定（19 号票） ----

    def _make_draft_driver(request: Request):
        """开课收敛会话的 driver：环境凭证 + 可选兼容端点。"""
        import os

        return SessionDriver(
            store=store,
            broker=request.app.state.broker,
            base_url=os.environ.get("DEMO_BASE_URL") or None,
            model=os.environ.get("DEMO_MODEL") or None,
        )

    @protected.post("/api/tasks/draft")
    async def create_draft(body: dict, request: Request) -> dict:
        """开课表单提交：建任务 + 后台 SDK 会话把表单收敛成 MISSION/SPEC 草案。"""
        missing = [k for k in REQUIRED_FORM_KEYS if not body.get(k)]
        if missing:
            raise HTTPException(status_code=422, detail=f"缺少必填要素：{', '.join(missing)}")
        if body["gate_mode"] not in VALID_GATE_MODES:
            raise HTTPException(
                status_code=422, detail=f"gate_mode 只能是 {'/'.join(VALID_GATE_MODES)}"
            )
        task_id = f"course-{uuid.uuid4().hex[:8]}"
        driver = _make_draft_driver(request)
        workspace = driver.prepare_workspace(WORKSPACES_DIR / task_id)
        store.create_task(task_id, slug=task_id)
        store.update_task(
            task_id,
            status="drafting",
            prompt=DRAFT_PROMPT.format(
                form_json=json.dumps(body, ensure_ascii=False)
            ),
            workspace=str(workspace.resolve()),
            gate_mode=body["gate_mode"],
        )

        async def run() -> None:
            try:
                await driver.run_session(
                    task_id, store.get_task(task_id)["prompt"], cwd=workspace,
                    max_turns=24, max_budget_usd=1.0,
                )
            except Exception:
                store.update_task(task_id, status="failed")

        bg = asyncio.create_task(run())
        hold_background(bg)
        return {"task_id": task_id, "process_url": f"/process/{task_id}"}

    def _read_draft_files(workspace: Path) -> dict:
        """读草案两件套（skill 布局在 workspace/ 子目录；缺文件给空串）。"""
        docs = workspace / WORKSPACE_DOCS
        return {
            "mission_md": (docs / MISSION_FILE).read_text(encoding="utf-8")
            if (docs / MISSION_FILE).is_file() else "",
            "spec_md": (docs / SPEC_FILE).read_text(encoding="utf-8")
            if (docs / SPEC_FILE).is_file() else "",
        }

    @protected.get("/api/tasks/{task_id}/draft")
    def get_draft(task_id: str) -> dict:
        """回显草案（过程页/编辑器共用；收敛完成后自动可编辑）。"""
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        ws = Path(task["workspace"]) if task.get("workspace") else None
        return {
            "status": task["status"],
            "gate_mode": task.get("gate_mode"),
            **(_read_draft_files(ws) if ws else {"mission_md": "", "spec_md": ""}),
        }

    @protected.put("/api/tasks/{task_id}/draft")
    def save_draft(task_id: str, body: dict) -> dict:
        """站长在线编辑草案：整份覆盖写回工作区文件（收敛中拒绝，防覆盖未完稿）。"""
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        if task["status"] in ("locked", "drafting"):
            raise HTTPException(
                status_code=409,
                detail=f"当前状态 {task['status']} 不可编辑（锁定后只读、收敛中防覆盖）",
            )
        ws = Path(task["workspace"]) if task.get("workspace") else None
        if ws is None:
            raise HTTPException(status_code=409, detail="任务无工作区")
        docs = ws / WORKSPACE_DOCS
        docs.mkdir(exist_ok=True)
        for key, filename in (("mission_md", MISSION_FILE), ("spec_md", SPEC_FILE)):
            if isinstance(body.get(key), str):
                (docs / filename).write_text(body[key], encoding="utf-8")
        return {"status": "saved"}

    @protected.post("/api/tasks/{task_id}/lock")
    async def lock_draft(task_id: str, request: Request) -> dict:
        """锁定任务定义：开跑前方向锁死。gate_mode 决定走全自动（20）还是逐批（21）。"""
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        # generating 拒绝双跑；locked 允许重触发（上次点火失败/重启后救场）；
        # 其余（drafting 中 / failed / 已完成）不可锁定
        if task["status"] == "generating":
            raise HTTPException(status_code=409, detail="生成循环已在跑，勿重复点火")
        if task["status"] not in ("session_done", "locked"):
            raise HTTPException(
                status_code=409,
                detail=f"当前状态 {task['status']} 不可锁定（收敛中稍后；failed 请弃单重开）",
            )
        store.update_task(task_id, status="locked")
        gate_mode = task.get("gate_mode")

        # 全自动模式：锁定即点火批次生成循环（21 号票接 batch 模式的验收挂起点）。
        # generating 在此同步置位：防二次 lock 双跑，且规划会话期间 SSE 不因
        # locked 被当终态关流。
        if gate_mode == "auto":
            from app.batch_loop import resume_generation

            store.update_task(task_id, status="generating")

            driver = _make_draft_driver(request)
            ws = Path(task["workspace"])

            async def run() -> None:
                try:
                    # 规划会话产 course.json（章列表唯一来源），再进批次循环
                    #（循环重入复用崩溃续跑同一条路径，解析兜底在那边统一处理）
                    await driver.run_session(task_id, PLAN_PROMPT, cwd=ws)
                    if not await resume_generation(
                        task_id, store=store, driver=driver
                    ):
                        raise RuntimeError("规划会话未产出可用章列表")
                except Exception as e:
                    print(f"❌ 任务 {task_id} 生成循环失败：{e}")
                    store.update_task(task_id, status="failed")

            hold_background(asyncio.create_task(run()))
        return {
            "status": "locked",
            "gate_mode": gate_mode,
            "process_url": f"/process/{task_id}",
        }

    # ---- 逐批验收（21 号票） ----

    def _chapters_of(task: dict) -> list[dict]:
        """从 course.json 读章列表（批次报告与打回回退都靠它）。"""
        ws = task.get("workspace")
        if not ws:
            return []
        cj = Path(ws) / "course.json"
        if not cj.is_file():
            return []
        try:
            lessons = json.loads(cj.read_text(encoding="utf-8")).get("lessons", [])
            return [{"num": f"{int(l['number']):02d}", "title": str(l["title"])} for l in lessons]
        except (ValueError, KeyError, TypeError):
            return []

    @protected.get("/api/tasks/{task_id}/batches")
    def task_batches(task_id: str) -> dict:
        """批次报告：各批质检结果 + 章节标题预览 + NOTES 尾部（衔接约束）。"""
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        chapters = _chapters_of(task)
        from app.batch_loop import BATCH_SIZE

        batches = [
            chapters[i : i + BATCH_SIZE] for i in range(0, len(chapters), BATCH_SIZE)
        ]
        # 各批质检（quality 事件里 batch 维度聚最新一条）
        qc_by_batch: dict[int, dict] = {}
        for e in store.query_events(task_id, kind=EventKind.QUALITY):
            p = e.payload
            if "batch" in p:
                qc_by_batch[p["batch"]] = p
        reports = []
        for bi, batch in enumerate(batches):
            qc = qc_by_batch.get(bi)
            reports.append(
                {
                    "batch": bi,
                    "chapters": batch,
                    "quality": qc,
                    "state": (
                        "done" if (task.get("checkpoint") or {}).get("batch", 0) > bi
                        else "pending"
                    ),
                }
            )
        notes_tail = ""
        ws = task.get("workspace")
        notes = Path(ws, "workspace", "NOTES.md") if ws else None
        if notes and notes.is_file():
            notes_tail = notes.read_text(encoding="utf-8")[-600:]
        return {
            "status": task["status"],
            "gate_mode": task.get("gate_mode"),
            "checkpoint": task.get("checkpoint"),
            "batches": reports,
            "notes_tail": notes_tail,
        }

    @protected.post("/api/tasks/{task_id}/batches/approve")
    async def approve_batch(task_id: str, request: Request) -> dict:
        """放行当前批：deferred → 后台续跑（全批完成时循环自己落 generated）。"""
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        if task["status"] != "deferred":
            raise HTTPException(status_code=409, detail=f"当前状态 {task['status']} 无待验收批")
        from app.batch_loop import resume_generation

        driver = _make_draft_driver(request)

        async def run() -> None:
            try:
                await resume_generation(task_id, store=store, driver=driver)
            except Exception as e:
                print(f"❌ 任务 {task_id} 放行后续跑失败：{e}")
                store.update_task(task_id, status="failed")

        hold_background(asyncio.create_task(run()))
        return {"status": "resumed"}

    @protected.post("/api/tasks/{task_id}/batches/reject")
    async def reject_batch_api(task_id: str, body: dict, request: Request) -> dict:
        """打回当前批：评语进 NOTES.md + checkpoint 回退一批 + 后台重做该批。"""
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        if task["status"] != "deferred":
            raise HTTPException(status_code=409, detail=f"当前状态 {task['status']} 无待验收批")
        comment = str(body.get("comment") or "").strip()
        if not comment:
            raise HTTPException(status_code=422, detail="打回必须附评语（会写进 NOTES 供重做读取）")
        from app.batch_loop import reject_batch, resume_generation

        rolled = reject_batch(task_id, store=store, comment=comment)
        if rolled is None:
            raise HTTPException(status_code=409, detail="没有可打回的批次")
        driver = _make_draft_driver(request)

        async def run() -> None:
            try:
                await resume_generation(task_id, store=store, driver=driver)
            except Exception as e:
                print(f"❌ 任务 {task_id} 打回重做失败：{e}")
                store.update_task(task_id, status="failed")

        hold_background(asyncio.create_task(run()))
        return {"status": "redoing", "checkpoint": rolled}

    # ---- 发布闸门与披露扫描（22 号票） ----

    GATE_DIR = "gate"

    def _gate_file(task: dict, name: str) -> Path | None:
        ws = task.get("workspace")
        return Path(ws, GATE_DIR, name) if ws else None

    def _load_gate(task: dict) -> dict:
        f = _gate_file(task, "disclosure.json")
        if f and f.is_file():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                pass
        return {"findings": [], "decisions": {}}

    def _save_gate(task: dict, gate: dict) -> None:
        f = _gate_file(task, "disclosure.json")
        if f:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(gate, ensure_ascii=False, indent=2), encoding="utf-8")

    @protected.post("/api/tasks/{task_id}/gate/scan")
    async def gate_scan(task_id: str, request: Request) -> dict:
        """两段式披露扫描：硬规则扫描（同步）+ agent 语境复核（后台）。

        同时强制 course.json status=manual-review（默认人工闸门——全自动生成
        不等于自动上架，发布决定权在站长）。
        """
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        if task["status"] not in ("generated", "gated"):
            raise HTTPException(
                status_code=409,
                detail=f"当前状态 {task['status']} 未到闸门（课程完成后才扫）",
            )
        from app.disclosure import scan_disclosure

        ws = Path(task["workspace"])
        findings = scan_disclosure(ws)
        gate = {"findings": findings, "decisions": {}}
        _save_gate(task, gate)
        # 默认人工闸门：course.json 无 status 或不是 manual-review 一律改写
        course_json = ws / "course.json"
        if course_json.is_file():
            try:
                data = json.loads(course_json.read_text(encoding="utf-8"))
                if data.get("status") != "manual-review":
                    data["status"] = "manual-review"
                    course_json.write_text(
                        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
            except ValueError:
                pass
        # 第二段：agent 语境复核（误报剔除/漏报补充）后台跑，结论写 gate/review.md
        review_prompt = (
            "请复核工作区 gate/findings.json 里的披露扫描命中清单：逐条判断是否"
    "真的是「生产过程泄漏」（误报剔除），并通读 lessons/*.html 补充脚本漏抓的"
    "命中（黑话：内部资料/样章/rubric/质检/生成过程等；私有路径；内部文档名）。"
    "把结论写到 gate/review.md：每条命中一段（确认/误报/新增 + 一句理由）。"
    "只写复核文件，不要改正文。"
        )
        (ws / GATE_DIR).mkdir(parents=True, exist_ok=True)
        (ws / GATE_DIR / "findings.json").write_text(
            json.dumps(findings, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        driver = _make_draft_driver(request)

        async def run() -> None:
            try:
                await driver.run_session(task_id, review_prompt, cwd=ws, max_turns=16, max_budget_usd=0.5)
            except Exception as e:
                print(f"❌ 任务 {task_id} 闸门复核失败：{e}")

        hold_background(asyncio.create_task(run()))
        store.append_events(
            task_id,
            [GenEvent(EventKind.QUALITY, {"phase": "disclosure-scan", "findings": len(findings)})],
        )
        return {"findings": len(findings), "gate": gate}

    @protected.get("/api/tasks/{task_id}/gate")
    def gate_report(task_id: str) -> dict:
        """闸门报告：披露命中清单 + 裁决进度 + agent 复核意见 + 整课回归末次质检。"""
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        gate = _load_gate(task)
        review_md = ""
        f = _gate_file(task, "review.md")
        if f and f.is_file():
            review_md = f.read_text(encoding="utf-8")[-2000:]
        last_qc = None
        for e in store.query_events(task_id, kind=EventKind.QUALITY):
            last_qc = e.payload
        return {
            "status": task["status"],
            "findings": gate["findings"],
            "decisions": gate["decisions"],
            "review_md": review_md,
            "last_quality": last_qc,
        }

    @protected.post("/api/tasks/{task_id}/gate/decide")
    def gate_decide(task_id: str, body: dict) -> dict:
        """逐条裁决：fix（改后重扫）/ remove（删）/ waive（豁免必须留证）。"""
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        gate = _load_gate(task)
        try:
            index = int(body.get("index"))
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="index 必须是命中项序号")
        action = body.get("action")
        if action not in ("fix", "remove", "waive"):
            raise HTTPException(status_code=422, detail="action 只能是 fix/remove/waive")
        note = str(body.get("note") or "").strip()
        if action == "waive" and not note:
            raise HTTPException(status_code=422, detail="豁免必须留证（note 必填）")
        if not 0 <= index < len(gate["findings"]):
            raise HTTPException(status_code=404, detail="命中项不存在")
        gate["decisions"][str(index)] = {"action": action, "note": note}
        _save_gate(task, gate)
        return {"index": index, "decided": gate["decisions"][str(index)]}

    @protected.post("/api/tasks/{task_id}/gate/pass")
    def gate_pass(task_id: str) -> dict:
        """闸门放行：全部命中已裁决才允许——course.json status=approved（23 票发布消费）。"""
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        if task["status"] != "generated":
            raise HTTPException(status_code=409, detail=f"当前状态 {task['status']} 不在闸门")
        gate = _load_gate(task)
        pending = [i for i in range(len(gate["findings"])) if str(i) not in gate["decisions"]]
        if pending:
            raise HTTPException(
                status_code=409,
                detail=f"还有 {len(pending)} 条命中未裁决（序号 {pending[:5]}…）",
            )
        ws = Path(task["workspace"])
        course_json = ws / "course.json"
        data = json.loads(course_json.read_text(encoding="utf-8"))
        data["status"] = "approved"
        course_json.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        store.update_task(task_id, status="gated")
        return {"status": "gated", "next": "发布（23 号票 publish）已解锁"}

    # ---- 发布端到端（23 号票）：闸门放行 → publish → 课对访客可见 ----

    REPO_ROOT = Path(__file__).resolve().parent.parent.parent

    def _publish_targets() -> tuple[Path, str]:
        """发布目标从环境注入（systemd 配真实值；本地 e2e 配 tmp/裸仓）。"""
        import os

        web_root = os.environ.get("SERVICE_WEB_ROOT")
        remote = os.environ.get("SERVICE_GIT_REMOTE")
        if not web_root or not remote:
            raise HTTPException(
                status_code=409,
                detail="发布目标未配置：需 SERVICE_WEB_ROOT 与 SERVICE_GIT_REMOTE 环境变量",
            )
        return Path(web_root), remote

    def _promote_course(task: dict, repo_root: Path) -> str:
        """生成课转正：workspaces/<tid>/ → repo courses/<slug>/（白名单拷贝）。

        白名单 = 课程本体（index.html/course.json/lessons/reference/assets/workspace），
        SDK 布线（.claude/.claude-config）与闸门记录（gate/）留在工作区。
        """
        import re
        import shutil

        ws = Path(task["workspace"])
        course = json.loads((ws / "course.json").read_text(encoding="utf-8"))
        slug = str(course.get("slug") or "").strip()
        if not slug:
            title = str(course.get("title") or "").strip()
            slug = re.sub(r"[^a-z0-9-]+", "-", title.lower()).strip("-") or "course"
        dest = repo_root / "courses" / slug
        dest.mkdir(parents=True, exist_ok=True)
        for name in ("index.html", "course.json", "lessons", "reference", "assets", "workspace"):
            src = ws / name
            if not src.exists():
                continue
            if src.is_dir():
                shutil.copytree(src, dest / name, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dest / name)
        return slug

    @protected.post("/api/tasks/{task_id}/publish")
    async def publish_task(task_id: str) -> dict:
        """发布生成课：闸门放行（gated+approved）→ 转正 → 14 号发布原语 → 访客可见。"""
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        if task["status"] != "gated":
            raise HTTPException(
                status_code=409,
                detail=f"当前状态 {task['status']} 未过闸门（gate/pass 放行后才能发布）",
            )
        from app.publish import PublishError, publish as run_publish

        web_root, remote = _publish_targets()
        try:
            slug = await asyncio.to_thread(_promote_course, task, REPO_ROOT)
            result = await asyncio.to_thread(
                run_publish,
                slug,
                repo_root=REPO_ROOT,
                web_root=web_root,
                remote_url=remote,
            )
        except PublishError as e:
            raise HTTPException(status_code=500, detail=f"发布失败：{e}") from e
        store.update_task(task_id, status="published")
        return {
            "status": "published",
            "slug": result.slug,
            "commit_sha": result.commit_sha,
            "web_root": str(result.web_root),
        }

    @protected.post("/api/publish/{slug}")
    async def publish_existing(slug: str) -> dict:
        """通用发布口：手写课（rag 等已在 courses/ 的课）从同一入口触发发布。

        CVM 本地路径：build + 本地拷 web 根 + git push（手写课源已在 origin，
        push 是 no-op 对账），两类课共用一个口、web 根只有一个写入者。
        """
        from app.publish import PublishError, publish as run_publish

        course_dir = REPO_ROOT / "courses" / slug
        if not (course_dir / "course.json").is_file():
            raise HTTPException(status_code=404, detail=f"courses/{slug}/ 不存在")
        web_root, remote = _publish_targets()
        try:
            result = await asyncio.to_thread(
                run_publish,
                slug,
                repo_root=REPO_ROOT,
                web_root=web_root,
                remote_url=remote,
            )
        except PublishError as e:
            raise HTTPException(status_code=500, detail=f"发布失败：{e}") from e
        return {
            "status": "published",
            "slug": result.slug,
            "commit_sha": result.commit_sha,
            "web_root": str(result.web_root),
        }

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
