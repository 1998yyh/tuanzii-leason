"""服务配置：全部来自环境变量（systemd EnvironmentFile 注入），不进仓库。

监听地址/端口不进配置——「只绑回环」是安全不变量，写死在 app/__main__.py。
"""

from __future__ import annotations

import os
from functools import lru_cache


@lru_cache(maxsize=1)
def get_jwt_secret() -> str:
    """读共享 JWT 签名密钥（HS256，与 tuanzi-server-base 共用同一个值）。

    缺失直接炸（与 tuanzi-server-base jwt.strategy.ts 的构造期抛错对齐）：
    服务宁可起不来，也不能没有鉴权密钥裸奔。
    """
    secret = os.environ.get("JWT_SECRET")
    if not secret:
        raise RuntimeError("JWT_SECRET 未配置，请检查环境变量")
    return secret
