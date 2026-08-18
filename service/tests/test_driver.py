"""SessionDriver 封装的可离线测试面：凭证校验 + options 组装 + 工作区 skill 布线。

SDK 会话本身（ClaudeSDKClient 事件泵）是薄封装，按 spec 测试决策不测——
由端到端演示脚本（demo_session.py）实弹验证。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.driver import SKILL_NAME, DriverError, SessionDriver
from app.store import EventStore


@pytest.fixture
def driver(tmp_path: Path) -> SessionDriver:
    """带 tmp 事件库的 driver（store 是核心依赖，测试全走临时库）。"""
    return SessionDriver(store=EventStore(tmp_path / "test.db"))


def test_missing_api_key_clear_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, driver: SessionDriver
):
    """缺 ANTHROPIC_API_KEY：清晰报错点名环境变量，不崩进程。"""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(DriverError, match="ANTHROPIC_API_KEY"):
        driver.build_options(cwd=tmp_path)


def test_build_options_shape(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, driver: SessionDriver
):
    """options 组装：skill 加载（project 源 + 按名启用）、流式增量、
    thinking 摘要化、凭证透传、预算限额、超时兜底参数齐备。"""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-key")
    opts = driver.build_options(
        cwd=tmp_path, max_turns=5, max_budget_usd=1.0, resume_session_id="sess-1"
    )
    # skill 加载：cwd 的 .claude/skills/ 走 project 源发现，按名精确启用
    assert opts.setting_sources == ["project"]
    assert opts.skills == [SKILL_NAME]
    # 流式增量与思考摘要（Opus 4.7+ 默认只给签名，不配拿不到思考文本）
    assert opts.include_partial_messages is True
    assert opts.thinking == {"type": "adaptive", "display": "summarized"}
    # 凭证走 env 注入（不进仓库）；预算双保险透传；resume 凭据透传
    assert opts.env.get("ANTHROPIC_API_KEY") == "sk-test-key"
    assert opts.max_turns == 5
    assert opts.max_budget_usd == 1.0
    assert opts.resume == "sess-1"
    assert Path(opts.cwd) == tmp_path


def test_build_options_budget_defaults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, driver: SessionDriver
):
    """不传限额时挂默认兜底（失控任务被兜住），不裸奔无限会话。"""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-key")
    opts = driver.build_options(cwd=tmp_path)
    assert opts.max_turns is not None and opts.max_turns > 0
    assert opts.max_budget_usd is not None and opts.max_budget_usd > 0


def test_prepare_workspace_links_vendored_skill(tmp_path: Path, driver: SessionDriver):
    """工作区布线：vendored skill symlink 进 cwd/.claude/skills/，幂等可重跑。"""
    ws = driver.prepare_workspace(tmp_path / "ws")
    skill_md = ws / ".claude" / "skills" / SKILL_NAME / "SKILL.md"
    assert skill_md.is_file(), "skill 必须经 symlink 可读到（SDK project 源发现前提）"
    # 幂等：重复布线不炸
    ws2 = driver.prepare_workspace(tmp_path / "ws")
    assert (ws2 / ".claude" / "skills" / SKILL_NAME / "SKILL.md").is_file()
