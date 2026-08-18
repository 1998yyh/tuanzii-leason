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
    # 配置目录与宿主 Claude Code 隔离：宿主 settings.json 的 env 段
    # （AUTH_TOKEN/BASE_URL 等中转配置）不得泄漏进会话子进程
    assert opts.env.get("CLAUDE_CONFIG_DIR") == str(tmp_path / ".claude-config")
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


def test_build_options_base_url_and_model_passthrough(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    """兼容端点/模型显式注入构造函数：BASE_URL 进 env、model 进 options
    （DeepSeek 官方 Anthropic 兼容层场景）。"""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ds-key")
    driver = SessionDriver(
        store=EventStore(tmp_path / "s1.db"),
        base_url="https://api.deepseek.com/anthropic",
        model="deepseek-chat",
    )
    opts = driver.build_options(cwd=tmp_path)
    assert opts.env.get("ANTHROPIC_BASE_URL") == "https://api.deepseek.com/anthropic"
    assert opts.model == "deepseek-chat"


def test_build_options_shields_host_env_pollution(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, driver: SessionDriver
):
    """宿主环境隔离：宿主进程泄漏的中转配置（AUTH_TOKEN/模型映射等）必须被
    顶空——CLI 凭证优先级 AUTH_TOKEN > API_KEY，不顶空本会话凭证会被顶掉。"""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-mine")
    # 模拟宿主 Claude Code 泄漏的中转配置
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "host-leaked-token")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://host-leaked.example")
    monkeypatch.setenv("ANTHROPIC_DEFAULT_OPUS_MODEL", "glm-5.3")
    opts = driver.build_options(cwd=tmp_path)
    assert opts.env["ANTHROPIC_AUTH_TOKEN"] == ""
    assert opts.env["ANTHROPIC_BASE_URL"] == ""  # 未显式注入 base_url 时顶空
    assert opts.env["ANTHROPIC_DEFAULT_OPUS_MODEL"] == ""
    assert opts.env["ANTHROPIC_API_KEY"] == "sk-mine"  # 本会话凭证不受影响
    assert opts.model is None


def test_prepare_workspace_links_vendored_skill(tmp_path: Path, driver: SessionDriver):
    """工作区布线：skill symlink + 隔离配置目录 + 资产三件套预置，幂等可重跑。"""
    ws = driver.prepare_workspace(tmp_path / "ws")
    skill_md = ws / ".claude" / "skills" / SKILL_NAME / "SKILL.md"
    assert skill_md.is_file(), "skill 必须经 symlink 可读到（SDK project 源发现前提）"
    assert (ws / ".claude-config").is_dir(), "CLI 配置隔离目录必须就位"
    # 资产三件套：渲染产物固定引用，缺了 validate 必挂 LINK_TARGET_MISSING
    assert (ws / "assets" / "course.css").is_file()
    assert (ws / "assets" / "mermaid.min.js").is_file()
    assert (ws / "assets" / "course.js").is_file()
    # 幂等：重复布线不炸
    ws2 = driver.prepare_workspace(tmp_path / "ws")
    assert (ws2 / ".claude" / "skills" / SKILL_NAME / "SKILL.md").is_file()
