"""门户课程列表 API（首页课程 tab）：候选路径优先级与坏文件容错。

已发布 web 根（SERVICE_WEB_ROOT/courses.json）优先，回落仓库根构建产物；
坏 JSON 换下一个候选；PORTAL_BASE_URL 原样透传给前端拼跳转链接。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import REPO_ROOT, create_app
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


def _plant_courses(web_root: Path, slug: str = "demo-course") -> None:
    web_root.mkdir(parents=True, exist_ok=True)
    (web_root / "courses.json").write_text(
        json.dumps(
            [
                {
                    "slug": slug,
                    "title": "演示课程",
                    "subtitle": "副标题",
                    "description": "简介",
                    "moduleCount": 1,
                    "lessonCount": 4,
                    "path": f"courses/{slug}/index.html",
                    "status": "approved",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def test_courses_from_web_root_first(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """SERVICE_WEB_ROOT 配置时优先读已发布的 courses.json，并透传 PORTAL_BASE_URL。"""
    web_root = tmp_path / "web-root"
    _plant_courses(web_root)
    monkeypatch.setenv("SERVICE_WEB_ROOT", str(web_root))
    monkeypatch.setenv("PORTAL_BASE_URL", "http://localhost:8000")
    resp = client.get("/api/courses", headers=_auth())
    assert resp.status_code == 200
    body = resp.json()
    assert body["portal_base_url"] == "http://localhost:8000"
    assert [c["slug"] for c in body["courses"]] == ["demo-course"]


def test_courses_fall_back_to_repo_root(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """无 SERVICE_WEB_ROOT：回落仓库根 courses.json（本仓库构建产物必在）。"""
    monkeypatch.delenv("SERVICE_WEB_ROOT", raising=False)
    monkeypatch.delenv("PORTAL_BASE_URL", raising=False)
    resp = client.get("/api/courses", headers=_auth())
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body["courses"], list)
    assert (REPO_ROOT / "courses.json").is_file()  # 断言前提：构建产物确实在
    assert body["portal_base_url"] is None


def test_courses_broken_web_root_falls_back(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """web 根 courses.json 是坏 JSON：换下一个候选，不 500。"""
    web_root = tmp_path / "web-root"
    web_root.mkdir()
    (web_root / "courses.json").write_text("{坏掉的", encoding="utf-8")
    monkeypatch.setenv("SERVICE_WEB_ROOT", str(web_root))
    resp = client.get("/api/courses", headers=_auth())
    assert resp.status_code == 200
    assert isinstance(resp.json()["courses"], list)


def test_courses_requires_auth(client: TestClient):
    assert client.get("/api/courses").status_code == 401
