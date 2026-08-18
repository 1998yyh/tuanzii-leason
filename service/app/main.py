"""FastAPI 应用工厂：/health 公开探活，其余端点一律走 protected 路由器（JWT 护门）。

启动走 python -m app（见 app/__main__.py），本模块只定义工厂、import 无副作用。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request

from app.auth import TokenRejected, verify_access_token
from app.config import get_jwt_secret


def require_access_token(request: Request) -> str:
    """JWT 护门依赖：从 Authorization: Bearer 头提取 token，本地验签，失败一律 401。"""
    auth_header = request.headers.get("authorization", "")
    scheme, _, token = auth_header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="缺少 Bearer 凭证")
    try:
        return verify_access_token(token, get_jwt_secret())
    except TokenRejected as e:
        raise HTTPException(status_code=401, detail=str(e)) from e


def create_app() -> FastAPI:
    """构造 FastAPI 应用；构造期就校验 JWT_SECRET，缺失直接拒启（不裸奔）。"""
    get_jwt_secret()  # 触发密钥校验：宁可启动失败，也不能带病常驻

    app = FastAPI(title="团子课堂生成服务", version="0.1.0")

    @app.get("/health")
    def health() -> dict:
        """公开健康检查：systemd / Nginx 探活用。"""
        return {"status": "ok"}

    # 受保护路由器：新端点一律注册到这里（默认带 JWT 依赖）；
    # 要开公开端点必须站长明确同意（见 service/README.md），不要直接挂到 app 上。
    protected = APIRouter(dependencies=[Depends(require_access_token)])
    app.include_router(protected)

    @protected.get("/api/me")
    def me(sub: str = Depends(require_access_token)) -> dict:
        """受保护示例端点：回显 token 的 sub，兼作鉴权链路自检。"""
        return {"sub": sub}

    return app
