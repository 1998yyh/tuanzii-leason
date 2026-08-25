"""登录链路：/api/auth/login 代理三分支 + dev-token 直通道 + SPA 伺服回退。

Seam = HTTP API（进程内 TestClient）；httpx.post 打桩，不碰真实 tuanzi-server-base；
SPA dist 用 tmp 目录哨兵，不碰真构建产物。
"""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.auth import verify_access_token
from app.main import create_app
from tests.token_factory import TEST_SECRET

# SPA 哨兵串：index.html 里的唯一标记，断言回退到的就是它而不是别的 HTML
SPA_SENTINEL = "tuanzii-workbench-spa"


@pytest.fixture
def spa_dist(tmp_path: Path) -> Path:
    """tmp 造 SPA dist：哨兵 index.html + assets 直出文件。"""
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text(f"<!-- {SPA_SENTINEL} -->", encoding="utf-8")
    (tmp_path / "assets" / "sentinel.js").write_text("// sentinel", encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(spa_dist: Path) -> TestClient:
    return TestClient(create_app(workbench_dist=spa_dist))


def _fake_response(status_code: int, payload: dict) -> httpx.Response:
    """构造假的 server-base 响应（带 request 防属性访问炸毛）。"""
    return httpx.Response(
        status_code, json=payload, request=httpx.Request("POST", "http://fake")
    )


def test_spa_shell_public(client: TestClient):
    """SPA 伺服：前端路由（/login、/、/process/任意）回退 index.html 公开直出；dist 资产命中直出。"""
    for path in ("/login", "/", "/process/whatever-task"):
        resp = client.get(path)
        assert resp.status_code == 200
        assert SPA_SENTINEL in resp.text
    resp = client.get("/assets/sentinel.js")
    assert resp.status_code == 200
    assert resp.text == "// sentinel"


def test_spa_fallback_excludes_api(client: TestClient):
    """未知 /api·/preview·/static 路径保 JSON 404——绝不回 index.html（API 客户端收到 HTML 会懵）。"""
    for path in ("/api/nope-nope", "/preview/nope/x", "/static/auth.js"):
        resp = client.get(path)
        assert resp.status_code == 404
        assert resp.headers["content-type"].startswith("application/json")


def test_login_success_returns_access_token_only(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """代理成功：回传 accessToken；refreshToken 按设计丢弃（不代理 refresh，见 ADR-0001）。"""
    captured: dict = {}

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["json"] = json
        return _fake_response(200, {"accessToken": "tok-abc", "refreshToken": "drop-me"})

    monkeypatch.setattr(httpx, "post", fake_post)
    resp = client.post("/api/auth/login", json={"login": "chief", "password": "pw"})
    assert resp.status_code == 200
    assert resp.json() == {"accessToken": "tok-abc"}
    assert captured["json"] == {"login": "chief", "password": "pw"}


def test_login_base_url_trailing_slash_normalized(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """env 值带尾斜杠：rstrip 规范化，绝不拼出 //auth/login 双斜杠。"""
    monkeypatch.setenv("TUANZI_AUTH_BASE", "http://43.140.214.49/api/")
    captured: dict = {}

    def fake_post(url, json, timeout):
        captured["url"] = url
        return _fake_response(200, {"accessToken": "t"})

    monkeypatch.setattr(httpx, "post", fake_post)
    resp = client.post("/api/auth/login", json={"login": "a", "password": "b"})
    assert resp.status_code == 200
    assert captured["url"] == "http://43.140.214.49/api/auth/login"


def test_login_bad_credentials(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """server-base 拒（401 等非 200/201）→ 统一 401「用户名或密码错误」。"""
    monkeypatch.setattr(
        httpx, "post", lambda *a, **k: _fake_response(401, {"message": "Unauthorized"})
    )
    resp = client.post("/api/auth/login", json={"login": "a", "password": "bad"})
    assert resp.status_code == 401
    assert "用户名或密码错误" in resp.json()["detail"]


def test_login_upstream_unreachable(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """server-base 不可达（连接错误）→ 502。"""
    def boom(*a, **k):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "post", boom)
    resp = client.post("/api/auth/login", json={"login": "a", "password": "b"})
    assert resp.status_code == 502
    assert "登录服务不可达" in resp.json()["detail"]


def test_login_upstream_missing_access_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """server-base 200 但响应缺 accessToken → 502 响应异常（不裸漏 KeyError）。"""
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _fake_response(200, {"nope": 1}))
    resp = client.post("/api/auth/login", json={"login": "a", "password": "b"})
    assert resp.status_code == 502


def test_dev_token_404_without_env(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """未配 DEV_LOGIN：直通道 404（生产形态，等于不存在）。"""
    monkeypatch.delenv("DEV_LOGIN", raising=False)
    resp = client.post("/api/auth/dev-token")
    assert resp.status_code == 404


def test_dev_token_issues_valid_chief_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """DEV_LOGIN=1：直签 sub=chief 的 access token，且能通过本地验签链路。"""
    monkeypatch.setenv("DEV_LOGIN", "1")
    resp = client.post("/api/auth/dev-token")
    assert resp.status_code == 200
    token = resp.json()["accessToken"]
    assert verify_access_token(token, TEST_SECRET) == "chief"
