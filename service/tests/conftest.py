"""pytest 全局夹具：把测试密钥注入环境变量。

服务从 JWT_SECRET 环境变量读密钥；每个测试统一注入测试密钥并清掉缓存，
测后再清一次，保证用例之间互不串味。
"""

from __future__ import annotations

import pytest

from app.config import get_jwt_secret
from tests.token_factory import TEST_SECRET


@pytest.fixture(autouse=True)
def jwt_secret_env(monkeypatch: pytest.MonkeyPatch):
    """注入测试密钥 + 清缓存；测试结束后再清一次。"""
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    get_jwt_secret.cache_clear()
    yield
    get_jwt_secret.cache_clear()
