"""统一事件模型的行为规格：SDK 消息 → 四类事件的分类（03 敲定的信号集）。

用 SDK 真类型构造消息当输入（测的是我们的分类逻辑，不是 SDK 本身）。
"""

from __future__ import annotations

from claude_agent_sdk import (
    AssistantMessage,
    StreamEvent,
    TextBlock,
    ThinkingBlock,
    ToolUseBlock,
)

from app.events import EventKind, classify_message, classify_stream_event


def _assistant(*blocks) -> AssistantMessage:
    return AssistantMessage(content=list(blocks), model="test-model")


def test_classify_assistant_message_three_kinds():
    """一次 assistant 消息的混合 block → 按序产出思考/正文/工具三类事件。"""
    msg = _assistant(
        ThinkingBlock(thinking="先想清楚再动手", signature="sig-1"),
        TextBlock(text="我来读取课程目录。"),
        ToolUseBlock(id="tool-1", name="Read", input={"file_path": "/tmp/x.md"}),
    )
    events = classify_message(msg)
    assert [e.kind for e in events] == [
        EventKind.THINKING,
        EventKind.TEXT,
        EventKind.TOOL,
    ]
    assert events[0].payload == {"text": "先想清楚再动手"}
    assert events[1].payload == {"text": "我来读取课程目录。"}
    assert events[2].payload == {
        "id": "tool-1",
        "name": "Read",
        "input": {"file_path": "/tmp/x.md"},
    }


def test_classify_skips_unknown_blocks():
    """未知 block 类型跳过不炸（对未来 SDK 演化鲁棒）。"""
    msg = _assistant(TextBlock(text="正文"))
    msg.content.append(object())  # 塞一个不是 block 的东西
    events = classify_message(msg)
    assert [e.kind for e in events] == [EventKind.TEXT]


def test_classify_stream_event_text_delta():
    """StreamEvent 文本增量 → 正文类 partial 事件。"""
    se = StreamEvent(
        uuid="u1",
        session_id="s1",
        event={
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "text_delta", "text": "半句话"},
        },
    )
    events = classify_stream_event(se)
    assert len(events) == 1
    assert events[0].kind is EventKind.TEXT
    assert events[0].payload == {"text": "半句话", "partial": True}


def test_classify_stream_event_thinking_and_tool_input_deltas():
    """StreamEvent 思考增量与工具入参增量 → 各归其类。"""
    thinking_se = StreamEvent(
        uuid="u2",
        session_id="s1",
        event={
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "thinking_delta", "thinking": "想想"},
        },
    )
    tool_se = StreamEvent(
        uuid="u3",
        session_id="s1",
        event={
            "type": "content_block_delta",
            "index": 1,
            "delta": {"type": "input_json_delta", "partial_json": '{"a":'},
        },
    )
    kinds = classify_stream_event(thinking_se) + classify_stream_event(tool_se)
    assert [e.kind for e in kinds] == [EventKind.THINKING, EventKind.TOOL]
    assert kinds[0].payload == {"text": "想想", "partial": True}
    assert kinds[1].payload == {"partial_json": '{"a":', "partial": True}


def test_classify_stream_event_ignores_non_delta_frames():
    """message_start / ping 等非增量帧 → 不产事件。"""
    se = StreamEvent(
        uuid="u4",
        session_id="s1",
        event={"type": "message_start", "message": {}},
    )
    assert classify_stream_event(se) == []
