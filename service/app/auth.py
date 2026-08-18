"""JWT 本地验签：与 tuanzi-server-base 的 jwt.strategy.ts 逐字对齐的判定逻辑。"""

from __future__ import annotations

import jwt


class TokenRejected(Exception):
    """token 被拒（过期/类型不对/签名错等）；HTTP 层统一转 401。"""


def verify_access_token(token: str, secret: str) -> str:
    """验签 access token；通过返回 sub（单用户，验签过即授权，不比对 sub）。"""
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.InvalidTokenError as e:
        # 验签失败/过期/格式坏，统一拒绝（对齐 passport-jwt 的「验签不过即 401」）
        raise TokenRejected("token 验签未通过") from e
    if payload.get("type") != "access":
        # 缺 type 字段或 type 非 access（如 refresh 冒充），一律拒绝
        raise TokenRejected("只接受 access 类型令牌")
    sub = payload.get("sub")
    if not sub:
        # 缺 sub 的畸形 payload 同样拒绝，不让 KeyError 裸漏成 500
        raise TokenRejected("payload 缺少 sub")
    return sub
