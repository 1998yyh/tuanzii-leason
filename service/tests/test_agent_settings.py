"""Agent 设置（首页设置 tab）：提示词覆盖/恢复默认 API + 渲染回落机制。

覆盖值落 settings 表（key = prompt:<NAME>），使用点走 render_prompt：
覆盖模板缺占位符翻车回落默认模板并打警告——手滑不能废掉生产线。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.prompts import PROMPT_DEFAULTS, PROMPT_META, get_prompt, render_prompt
from app.store import EventStore
from tests.token_factory import make_token


@pytest.fixture
def store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "test.db")


@pytest.fixture
def client(store: EventStore) -> TestClient:
    return TestClient(create_app(store))


def _auth() -> dict:
    return {"Authorization": f"Bearer {make_token()}"}


def test_list_prompts_defaults(client: TestClient):
    """默认态：四条注册提示词全到齐，均未覆盖，value 即代码默认。"""
    resp = client.get("/api/settings/prompts", headers=_auth())
    assert resp.status_code == 200
    prompts = resp.json()["prompts"]
    assert {p["name"] for p in prompts} == set(PROMPT_DEFAULTS)
    for p in prompts:
        assert p["overridden"] is False
        assert p["value"] == PROMPT_DEFAULTS[p["name"]]
        assert p["placeholders"] == PROMPT_META[p["name"]]["placeholders"]


def test_put_prompt_override(client: TestClient, store: EventStore):
    """覆盖后 GET 生效值即覆盖值，get_prompt 同步读到（生产线用同一条通路）。"""
    custom = "自定义写作指令：{course_root} / {done_list} / {chapter_list}"
    resp = client.put(
        "/api/settings/prompts/WRITE_BATCH_PROMPT",
        headers=_auth(),
        json={"value": custom},
    )
    assert resp.status_code == 200
    assert resp.json()["overridden"] is True
    assert get_prompt(store, "WRITE_BATCH_PROMPT") == custom
    listed = client.get("/api/settings/prompts", headers=_auth()).json()["prompts"]
    item = next(p for p in listed if p["name"] == "WRITE_BATCH_PROMPT")
    assert item["value"] == custom and item["overridden"] is True


def test_put_prompt_reset_to_default(client: TestClient, store: EventStore):
    """value=null 恢复默认：settings 表记录删除，回落代码默认。"""
    client.put(
        "/api/settings/prompts/PLAN_PROMPT", headers=_auth(), json={"value": "改{ws}"}
    )
    resp = client.put(
        "/api/settings/prompts/PLAN_PROMPT", headers=_auth(), json={"value": None}
    )
    assert resp.status_code == 200
    assert resp.json()["overridden"] is False
    assert get_prompt(store, "PLAN_PROMPT") == PROMPT_DEFAULTS["PLAN_PROMPT"]


def test_put_prompt_empty_rejected(client: TestClient):
    """空串/空白串不是合法覆盖值（想恢复默认该传 null）：422。"""
    resp = client.put(
        "/api/settings/prompts/PLAN_PROMPT", headers=_auth(), json={"value": "  "}
    )
    assert resp.status_code == 422


def test_put_prompt_unknown_name_404(client: TestClient):
    resp = client.put(
        "/api/settings/prompts/NO_SUCH_PROMPT", headers=_auth(), json={"value": "x"}
    )
    assert resp.status_code == 404


def test_prompts_api_requires_auth(client: TestClient):
    assert client.get("/api/settings/prompts").status_code == 401
    assert client.put(
        "/api/settings/prompts/PLAN_PROMPT", json={"value": "x"}
    ).status_code == 401


def test_render_prompt_falls_back_on_broken_override(store: EventStore):
    """覆盖模板缺占位符渲染翻车 → 回落默认模板（生产不停），结果不含覆盖痕迹。"""
    store.set_setting("prompt:WRITE_BATCH_PROMPT", "我把占位符全删了，哈哈")
    out = render_prompt(
        store,
        "WRITE_BATCH_PROMPT",
        course_root="/tmp/course",
        done_list="（本批是第一批）",
        chapter_list="- 第 01 章：开篇",
    )
    assert out == PROMPT_DEFAULTS["WRITE_BATCH_PROMPT"].format(
        course_root="/tmp/course",
        done_list="（本批是第一批）",
        chapter_list="- 第 01 章：开篇",
    )


def test_render_prompt_default_template_error_raises(store: EventStore):
    """默认模板自己翻车是代码 bug：不兜底，直接炸出来。"""
    with pytest.raises(KeyError):
        render_prompt(store, "PLAN_PROMPT")  # 缺 ws 占位符


def test_get_prompt_unknown_name(store: EventStore):
    with pytest.raises(KeyError):
        get_prompt(store, "NO_SUCH_PROMPT")
