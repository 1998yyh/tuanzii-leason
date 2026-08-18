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
    ResultMessage,
    StreamEvent,
    SystemMessage,
)

from app.events import classify_message, classify_stream_event
from app.store import EventStore

SKILL_NAME = "teach-yourself-skill"
VENDOR_SKILLS = Path(__file__).resolve().parent.parent / "vendor" / "skills"

# 预算与超时双保险默认值（单课 $15-40 / 4-8h，默认值上浮兜底）
DEFAULT_MAX_TURNS = 600
DEFAULT_MAX_BUDGET_USD = 60.0
# 整会话墙钟超时：spec 8-12h 档取中位
SESSION_TIMEOUT_SECONDS = 10 * 3600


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

    def __init__(self, *, store: EventStore, vendor_skills: Path = VENDOR_SKILLS):
        self._store = store
        self._vendor_skills = vendor_skills

    # ---- 凭证 ----

    def _require_api_key(self) -> str:
        """凭证缺失给清晰报错（API key 按量计费、不进仓库，环境变量注入）。"""
        key = os.environ.get("ANTHROPIC_API_KEY")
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
        """
        skills_dir = workspace / ".claude" / "skills"
        skills_dir.mkdir(parents=True, exist_ok=True)
        link = skills_dir / SKILL_NAME
        if not link.exists():
            link.symlink_to(self._vendor_skills / SKILL_NAME, target_is_directory=True)
        return workspace

    # ---- options 组装 ----

    def build_options(
        self,
        *,
        cwd: Path,
        max_turns: int | None = None,
        max_budget_usd: float | None = None,
        resume_session_id: str | None = None,
    ) -> ClaudeAgentOptions:
        """组装会话 options；凭证缺失直接 DriverError。"""
        api_key = self._require_api_key()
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
            env={"ANTHROPIC_API_KEY": api_key},
        )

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
    ) -> SessionSummary:
        """跑一次完整会话：发 prompt → 消息流分类落库 → ResultMessage 收尾。

        失败语义：凭证缺失 / skill 未加载 / 超时 → DriverError（任务层记失败，
        服务进程不崩）。
        """
        options = self.build_options(
            cwd=cwd,
            max_turns=max_turns,
            max_budget_usd=max_budget_usd,
            resume_session_id=resume_session_id,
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
                        elif isinstance(message, ResultMessage):
                            self._store.update_task(
                                task_id,
                                status="session_done",
                                session_id=message.session_id,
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
