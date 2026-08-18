"""统一事件模型：SDK 会话产物 → 四类事件（03 敲定的信号集）。

四类：思考（thinking 摘要）/ 工具（调用与入参增量）/ 质检（validate 跑分）/
正文（增量文本）。质检类不来自 SDK block——由渲染校验管线侧构造，本模块只定义类型。
分类函数是纯函数：喂 SDK 消息对象，产出可 JSON 序列化的 GenEvent 列表。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    StreamEvent,
    TextBlock,
    ThinkingBlock,
    ToolUseBlock,
)


class EventKind(str, Enum):
    """事件类型：四类过程信号（过滤维度）+ 中途提问（独立交互，17 号票）。"""

    THINKING = "thinking"  # 思考摘要
    TOOL = "tool"          # 工具调用（含入参增量）
    QUALITY = "quality"    # 质检跑分（validate 管线产出）
    TEXT = "text"          # 正文增量
    ASK = "ask"            # 中途提问（can_use_tool 挂起时发出；答题后恢复）


@dataclass(frozen=True)
class GenEvent:
    """一条生成过程事件；payload 必须 JSON 可序列化（落 SQLite）。

    seq 是库内全局自增序号：append 时由 store 填充（内存构造默认 0），
    SSE / 回放消费端靠它做增量与去重。
    """

    kind: EventKind
    payload: dict[str, Any] = field(default_factory=dict)
    seq: int = 0


def classify_message(msg: AssistantMessage) -> list[GenEvent]:
    """AssistantMessage 的 content block 分类 → 事件（按 block 顺序）。"""
    events: list[GenEvent] = []
    for block in msg.content:
        if isinstance(block, ThinkingBlock):
            events.append(GenEvent(EventKind.THINKING, {"text": block.thinking}))
        elif isinstance(block, TextBlock):
            events.append(GenEvent(EventKind.TEXT, {"text": block.text}))
        elif isinstance(block, ToolUseBlock):
            events.append(
                GenEvent(
                    EventKind.TOOL,
                    {"id": block.id, "name": block.name, "input": block.input},
                )
            )
        # 未知 block 类型：跳过（对未来 SDK 演化鲁棒，不炸不丢其他 block）
    return events


def classify_stream_event(se: StreamEvent) -> list[GenEvent]:
    """StreamEvent（include_partial_messages 的增量帧）分类 → partial 事件。

    只消费 content_block_delta 帧（text/thinking/input_json 三种 delta），
    message_start / ping 等控制帧不产事件。
    消费端注意：partial TOOL 事件不带 tool id/name（增量帧里只有 partial_json），
    与最终 ToolUseBlock 靠流序关联；统计真实内容数时按 payload["partial"] 过滤
    （SDK 对同一段内容会先吐增量帧、再吐完整 AssistantMessage，两条流都落库）。
    """
    raw = se.event
    if raw.get("type") != "content_block_delta":
        return []
    delta = raw.get("delta") or {}
    delta_type = delta.get("type")
    if delta_type == "text_delta":
        return [GenEvent(EventKind.TEXT, {"text": delta.get("text", ""), "partial": True})]
    if delta_type == "thinking_delta":
        return [
            GenEvent(EventKind.THINKING, {"text": delta.get("thinking", ""), "partial": True})
        ]
    if delta_type == "input_json_delta":
        return [
            GenEvent(
                EventKind.TOOL,
                {"partial_json": delta.get("partial_json", ""), "partial": True},
            )
        ]
    return []
