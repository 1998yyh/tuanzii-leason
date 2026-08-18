"""测试脚手架：固定测试密钥 + 现签 token 帮助函数。

现签逻辑对齐 tuanzi-server-base 的 auth.service.ts：payload 形状 {sub, type}，
HS256 签名，access TTL 默认 7200s。
"""

from __future__ import annotations

import time

import jwt

# 测试专用密钥（固定字面量即真相来源，与生产 JWT_SECRET 无关）
TEST_SECRET = "unit-test-shared-secret-not-for-production"

# access TTL 与 tuanzi-server-base 默认一致：7200s
ACCESS_TTL_SECONDS = 7200


def make_token(
    *,
    secret: str = TEST_SECRET,
    sub: str = "user-1",
    token_type: str = "access",
    expires_in: float = ACCESS_TTL_SECONDS,
) -> str:
    """按 {sub, type} 形状现签一个测试 token；exp 相对当前时间偏移。"""
    now = time.time()
    payload: dict = {"sub": sub, "type": token_type}
    if expires_in is not None:
        payload["exp"] = int(now + expires_in)
    return jwt.encode(payload, secret, algorithm="HS256")
