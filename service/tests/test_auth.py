"""Seam 3 —— verify_access_token 判定函数的行为规格。

对齐依据：spec.md「服务部署与鉴权」节伪代码 + tuanzi-server-base 的 jwt.strategy.ts。
用共享测试密钥现签 token，不碰 Nest、不碰网络。
"""

from __future__ import annotations

import pytest

from tests.token_factory import TEST_SECRET, make_token

from app.auth import TokenRejected, verify_access_token


def test_valid_access_token_returns_sub():
    """合法 access token：放行，返回签发时的 sub。"""
    token = make_token(sub="user-42")
    assert verify_access_token(token, TEST_SECRET) == "user-42"


def test_expired_token_rejected():
    """过期 token：拒绝（PyJWT 默认验 exp，对齐 ignoreExpiration: false）。"""
    token = make_token(expires_in=-10)
    with pytest.raises(TokenRejected):
        verify_access_token(token, TEST_SECRET)


def test_refresh_token_rejected():
    """refresh token（type 非 access）：拒绝，防止冒充 access 使用。"""
    token = make_token(token_type="refresh")
    with pytest.raises(TokenRejected):
        verify_access_token(token, TEST_SECRET)


def test_wrong_signature_rejected():
    """签名错（非共享密钥签的 token）：拒绝。"""
    token = make_token(secret="attacker-secret-not-the-shared-one")
    with pytest.raises(TokenRejected):
        verify_access_token(token, TEST_SECRET)


def test_payload_without_type_rejected():
    """畸形 payload（缺 type 字段）：拒绝，不能让 KeyError 裸漏成 500。"""
    token = make_token(expires_in=None)  # expires_in=None 时 helper 不写 exp；再手工去掉 type
    import jwt as pyjwt

    payload = pyjwt.decode(token, TEST_SECRET, algorithms=["HS256"])
    del payload["type"]
    malformed = pyjwt.encode(payload, TEST_SECRET, algorithm="HS256")
    with pytest.raises(TokenRejected):
        verify_access_token(malformed, TEST_SECRET)


def test_payload_without_sub_rejected():
    """畸形 payload（缺 sub 字段）：拒绝——「任一步失败 → 401」，不能 KeyError 裸漏成 500。"""
    token = make_token(expires_in=None)
    import jwt as pyjwt

    payload = pyjwt.decode(token, TEST_SECRET, algorithms=["HS256"])
    del payload["sub"]
    malformed = pyjwt.encode(payload, TEST_SECRET, algorithm="HS256")
    with pytest.raises(TokenRejected):
        verify_access_token(malformed, TEST_SECRET)
