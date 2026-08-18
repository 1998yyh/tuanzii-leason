"""HTTP 层护门行为：/health 公开探活，其余端点 JWT 护门（401）。

Seam = HTTP API（进程内 TestClient，不碰真实网络）。
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.token_factory import make_token


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_health_public_without_token(client: TestClient):
    """健康检查公开：无任何凭证也 200，供 systemd / Nginx 探活。"""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_protected_endpoint_rejects_missing_token(client: TestClient):
    """受保护端点：无 Bearer 凭证 → 401。"""
    resp = client.get("/api/me")
    assert resp.status_code == 401


def test_protected_endpoint_accepts_valid_token(client: TestClient):
    """受保护端点：合法 access token → 200 + 回显 sub。"""
    token = make_token(sub="user-7")
    resp = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json() == {"sub": "user-7"}


def test_protected_endpoint_rejects_bad_token(client: TestClient):
    """受保护端点：验签不过的 token（这里用 refresh 冒充）→ 401。"""
    token = make_token(token_type="refresh")
    resp = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


def test_app_refuses_to_start_without_jwt_secret(monkeypatch: pytest.MonkeyPatch):
    """缺 JWT_SECRET：应用工厂直接炸，宁可拒启也不能裸奔（对齐 jwt.strategy.ts 构造期抛错）。"""
    from app.config import get_jwt_secret

    monkeypatch.delenv("JWT_SECRET", raising=False)
    get_jwt_secret.cache_clear()
    with pytest.raises(RuntimeError):
        create_app()
    get_jwt_secret.cache_clear()
