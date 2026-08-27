"""Claude Agent SDK 会话驱动：ClaudeSDKClient 封装（全程不用 query()——不支持 interrupt）。

职责：
- vendored skill 加载：prepare_workspace 把 service/vendor/skills/ 下的 skill
  symlink 进课程工作区 cwd/.claude/skills/，SDK 走 project 源发现、按名精确启用
- options 组装：include_partial_messages 流式增量、thinking 摘要化（Opus 4.7+
  默认只给签名）、ANTHROPIC_API_KEY 注入、max_turns/max_budget_usd 预算双保险
- run_session 事件泵：SDK 消息分类落库；SystemMessage(init) 断言 skill 已加载
- 整会话 asyncio 超时兜底（8-12h 档），失控任务被兜住

SDK 会话状态机本身是薄封装，按 spec 测试决策不单测——由 demo_session.py 实弹验证。
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    PermissionResultAllow,
    ResultMessage,
    StreamEvent,
    SystemMessage,
    ToolPermissionContext,
)

from app.events import EventKind, GenEvent, classify_message, classify_stream_event
from app.questions import QuestionBroker
from app.store import EventStore

SKILL_NAME = "teach-yourself-skill"
ASK_TOOL_NAME = "AskUserQuestion"
# 课程共用资产模板（course.css/course.js/mermaid.min.js，vendored 自 courses/rag/assets/）：
# 渲染产物固定引用 assets/ 三件套，工作区不预置则 validate 必挂 LINK_TARGET_MISSING
ASSETS_TEMPLATE = Path(__file__).resolve().parent.parent / "vendor" / "assets-template"


def build_answer_map(questions: list, answer_list: list) -> dict:
    """站长按题序提交的答案数组 → 官方注入形状的 {问题文本: 答案} 映射。

    answers 短于 questions 时缺答补空串（不静默丢题）；多选答案保持原样（数组）。
    """
    padded = list(answer_list) + [""] * max(0, len(questions) - len(answer_list))
    answer_map: dict = {}
    for q, ans in zip(questions, padded):
        key = q.get("question") if isinstance(q, dict) else str(q)
        answer_map[key] = ans if ans is not None else ""
    return answer_map
VENDOR_SKILLS = Path(__file__).resolve().parent.parent / "vendor" / "skills"

# 预算与超时双保险默认值（单课 $15-40 / 4-8h，默认值上浮兜底）
DEFAULT_MAX_TURNS = 600
DEFAULT_MAX_BUDGET_USD = 60.0
# 整会话墙钟超时：spec 8-12h 档取中位
SESSION_TIMEOUT_SECONDS = 10 * 3600

# 宿主进程环境里可能泄漏的干扰键：SDK 子进程会继承整个 os.environ，
# 而宿主 Claude Code 把自己 settings.json 的 env 段（中转 AUTH_TOKEN/BASE_URL/
# 模型映射等）注入了进程环境——CLI 的凭证优先级 AUTH_TOKEN > API_KEY，
# 不顶空的话本会话凭证会被宿主配置顶掉。CLI 对空串视为未设置。
POLLUTED_ENV_KEYS = (
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_MODEL",
    "ANTHROPIC_SMALL_FAST_MODEL",
    "ANTHROPIC_REASONING_MODEL",
    "ANTHROPIC_DEFAULT_CLAUDE_MODEL",
    "ANTHROPIC_DEFAULT_FABLE_MODEL",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL",
    "ANTHROPIC_DEFAULT_OPUS_MODEL",
    "ANTHROPIC_DEFAULT_SONNET_MODEL",
)


class DriverError(Exception):
    """会话驱动失败（凭证缺失 / skill 未加载 / 超时 / SDK 异常）；不崩服务进程。"""


@dataclass(frozen=True)
class SessionSummary:
    """一次会话的收尾摘要（ResultMessage 落定后产出）。"""

    session_id: str
    cost_usd: float | None
    stop_reason: str | None
    num_events: int


class SessionDriver:
    """驱动带 teach-yourself-skill 的 SDK 会话，产物统一落事件库。"""

    def __init__(
        self,
        *,
        store: EventStore,
        vendor_skills: Path = VENDOR_SKILLS,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        broker: QuestionBroker | None = None,
    ):
        """api_key / base_url / model 显式注入（不从环境偷读——宿主进程可能带着别的
        中转配置，环境里的 ANTHROPIC_* 值分不清是用户设的还是泄漏的）。

        - 都不设：直连 Anthropic 用默认模型（spec 正路）
        - 设 base_url：切兼容端点（如 DeepSeek 官方 Anthropic 兼容层），须配 model
        - api_key：页面运行时配置的快照，优先于遗留环境变量
        - broker：中途提问的挂起/恢复信号台（默认与 store 配套自建）
        """
        self._store = store
        self._vendor_skills = vendor_skills
        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self._broker = broker or QuestionBroker(store)

    # ---- 凭证 ----

    def _require_api_key(self) -> str:
        """凭证缺失给清晰报错（优先页面快照，兼容旧环境变量注入）。"""
        key = self._api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise DriverError(
                "ANTHROPIC_API_KEY 未配置：请通过环境变量注入（systemd "
                "EnvironmentFile），凭证不进仓库"
            )
        return key

    # ---- 工作区布线 ----

    def prepare_workspace(self, workspace: Path) -> Path:
        """建工作区并布线 skill：vendored skill symlink 进 cwd/.claude/skills/。

        幂等：已布线的工作区重复调用无副作用。每门课一个 cwd，skill 布线天然隔离。
        同时建 CLI 隔离配置目录 .claude-config（见 build_options 的隔离说明），
        并预置课程资产三件套（渲染产物固定引用，缺了 validate 必挂）。
        """
        import shutil

        skills_dir = workspace / ".claude" / "skills"
        skills_dir.mkdir(parents=True, exist_ok=True)
        link = skills_dir / SKILL_NAME
        if not link.exists():
            link.symlink_to(self._vendor_skills / SKILL_NAME, target_is_directory=True)
        (workspace / ".claude-config").mkdir(exist_ok=True)
        if ASSETS_TEMPLATE.is_dir() and not (workspace / "assets").exists():
            shutil.copytree(ASSETS_TEMPLATE, workspace / "assets")
        return workspace

    # ---- options 组装 ----

    def build_options(
        self,
        *,
        cwd: Path,
        max_turns: int | None = None,
        max_budget_usd: float | None = None,
        resume_session_id: str | None = None,
        can_use_tool: object | None = None,
        hooks: dict | None = None,
    ) -> ClaudeAgentOptions:
        """组装会话 options；凭证缺失直接 DriverError。

        can_use_tool 由 run_session 注入（AskUserQuestion 挂起回调）；hooks 供
        PreToolUse 的 defer 决策（批次验收挂起，18/21 号票）注入；单独组装
        options（测试）时都不带。
        """
        api_key = self._require_api_key()
        env = {"ANTHROPIC_API_KEY": api_key}
        # 顶掉宿主泄漏的干扰键（见 POLLUTED_ENV_KEYS 说明）；空串 CLI 视为未设
        for key in POLLUTED_ENV_KEYS:
            env.setdefault(key, "")
        # 本会话显式指定的路由/模型最后落笔，覆盖上面的顶空值
        if self._base_url:
            env["ANTHROPIC_BASE_URL"] = self._base_url
        # CLI 配置目录隔离：宿主 ~/.claude 下的配置（含 env 段中转配置）不进会话。
        # 必须 resolve 成绝对路径——CLI 子进程会先 chdir 到 cwd，相对路径会被
        # 二次解析导致配置目录（含会话 JSONL）落错位置，resume 就找不回会话。
        env["CLAUDE_CONFIG_DIR"] = str((Path(cwd) / ".claude-config").resolve())
        return ClaudeAgentOptions(
            cwd=str(cwd),
            # skill：project 源发现 cwd/.claude/skills/，按名精确启用（通配符会在
            # connect 时报错；设置 skills 时 SDK 自动把 Skill 工具加进 allowedTools）
            setting_sources=["project"],
            skills=[SKILL_NAME],
            # 流式增量：打字机效果 + 工具入参增量的数据源
            include_partial_messages=True,
            # Opus 4.7+ 思考默认只给签名，显式摘要化才拿得到思考文本
            thinking={"type": "adaptive", "display": "summarized"},
            # 预算双保险兜底（调用方可收紧）
            max_turns=max_turns or DEFAULT_MAX_TURNS,
            max_budget_usd=max_budget_usd or DEFAULT_MAX_BUDGET_USD,
            resume=resume_session_id,
            model=self._model,
            env=env,
            can_use_tool=can_use_tool,  # type: ignore[arg-type]
            hooks=hooks,  # type: ignore[arg-type]
        )

    # ---- 中途提问：挂起与注入 ----

    def _make_permission_handler(self, task_id: str):
        """can_use_tool 回调：AskUserQuestion 落库挂起等答题，其余工具放行。"""

        async def handler(
            tool_name: str,
            tool_input: dict,
            context: ToolPermissionContext,
        ) -> PermissionResultAllow:
            if tool_name != ASK_TOOL_NAME:
                # 自用服务：生成流程的常规工具直接放行（权限收紧属后续票）
                return PermissionResultAllow()
            questions = tool_input.get("questions") or []
            qid = self._store.create_question(
                task_id,
                tool_use_id=context.tool_use_id or "",
                payload=questions,
            )
            # 提问进时间线（过程页右侧提问框据 questions API 渲染表单）
            self._store.append_events(
                task_id,
                [GenEvent(EventKind.ASK, {"qid": qid, "questions": questions})],
            )
            # 无限期挂起：进程健康、事件流不断，等站长答题唤醒
            await self._broker.wait_for_answer(qid)
            answer_list = self._broker.take_answers(qid)
            # 官方注入形状（user-input 文档）：questions 原样回传 + answers 映射
            return PermissionResultAllow(
                updated_input={
                    "questions": questions,
                    "answers": build_answer_map(questions, answer_list),
                }
            )

        return handler

    # ---- 事件泵 ----

    async def run_session(
        self,
        task_id: str,
        prompt: str,
        *,
        cwd: Path,
        max_turns: int | None = None,
        max_budget_usd: float | None = None,
        resume_session_id: str | None = None,
        hooks: dict | None = None,
        completion_status: str | None = "session_done",
    ) -> SessionSummary:
        """跑一次完整会话：发 prompt → 消息流分类落库 → ResultMessage 收尾。

        失败语义：凭证缺失 / skill 未加载 / 超时 / ResultMessage 错误 →
        DriverError（任务层记失败，服务进程不崩）。ResultMessage 带
        deferred_tool_use 时任务落 deferred（进程可退，凭 session_id resume
        续跑）。正常完成默认落 session_done；调用方也可传 None，待检查产物后
        自己推进状态。
        """
        options = self.build_options(
            cwd=cwd,
            max_turns=max_turns,
            max_budget_usd=max_budget_usd,
            resume_session_id=resume_session_id,
            can_use_tool=self._make_permission_handler(task_id),
            hooks=hooks,
        )
        num_events = 0
        try:
            async with asyncio.timeout(SESSION_TIMEOUT_SECONDS):
                async with ClaudeSDKClient(options=options) as client:
                    await client.query(prompt)
                    async for message in client.receive_response():
                        if isinstance(message, AssistantMessage):
                            events = classify_message(message)
                            self._store.append_events(task_id, events)
                            num_events += len(events)
                        elif isinstance(message, StreamEvent):
                            events = classify_stream_event(message)
                            if events:
                                self._store.append_events(task_id, events)
                                num_events += len(events)
                        elif isinstance(message, SystemMessage):
                            self._assert_skill_loaded(message)
                            self._capture_session_id(task_id, message)
                        elif isinstance(message, ResultMessage):
                            if message.is_error:
                                detail = (
                                    message.result
                                    or "; ".join(message.errors or [])
                                    or "SDK 未提供具体错误信息"
                                )
                                status = (
                                    f"（HTTP {message.api_error_status}）"
                                    if message.api_error_status is not None
                                    else ""
                                )
                                raise DriverError(f"SDK 返回错误结果{status}：{detail}")
                            # deferred_tool_use 非空 = PreToolUse hook 决策 defer：
                            # 会话停在这里，进程可退，凭 session_id resume 续跑
                            if message.deferred_tool_use:
                                self._store.update_task(
                                    task_id,
                                    status="deferred",
                                    session_id=message.session_id,
                                )
                            elif completion_status is not None:
                                self._store.update_task(
                                    task_id,
                                    status=completion_status,
                                    session_id=message.session_id,
                                )
                            else:
                                self._store.update_task(
                                    task_id, session_id=message.session_id
                                )
                            return SessionSummary(
                                session_id=message.session_id,
                                cost_usd=message.total_cost_usd,
                                stop_reason=message.stop_reason,
                                num_events=num_events,
                            )
        except TimeoutError as e:
            raise DriverError(
                f"会话超时（>{SESSION_TIMEOUT_SECONDS // 3600}h）被兜底截断"
            ) from e
        except DriverError:
            raise
        except Exception as e:  # SDK 子进程异常等：收敛为 DriverError，不崩进程
            raise DriverError(f"SDK 会话异常：{e}") from e
        raise DriverError("会话流结束但没有 ResultMessage（SDK 异常终止）")

    def _capture_session_id(self, task_id: str, message: SystemMessage) -> None:
        """init 帧提前把 session_id 落库——崩溃恢复（resume 续跑）的凭据，
        不能等到 ResultMessage（会话可能中途被 kill，到不了收尾帧）。"""
        if message.subtype != "init":
            return
        session_id = (message.data or {}).get("session_id")
        if session_id:
            self._store.update_task(task_id, session_id=session_id)

    def _assert_skill_loaded(self, message: SystemMessage) -> None:
        """会话 init 的 SystemMessage 断言 skill 真的加载了（03 票敲定的守门）。"""
        if message.subtype != "init":
            return
        loaded: Any = (message.data or {}).get("skills")
        names = (
            [s.get("name") if isinstance(s, dict) else s for s in loaded]
            if isinstance(loaded, list)
            else []
        )
        if SKILL_NAME not in names:
            raise DriverError(
                f"会话 init 断言失败：{SKILL_NAME} 未加载（skills={names}），"
                "检查 prepare_workspace 布线与 setting_sources 配置"
            )
