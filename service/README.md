# 团子课堂 · 生成服务

创作者侧后端：驱动 teach-yourself-skill 在 CVM 上跑完整课程生产流程。
与门户同仓不同目录（`service/`），**门户零依赖红线不管这里**——服务自由选型但保持 KISS。

- 技术栈：Python（FastAPI + claude-agent-sdk）+ PyJWT
- 只绑 `127.0.0.1:9100`（写死在 `app/__main__.py`，不进配置），公网走 Nginx 反代；API key / 发布权限永不出网
- 鉴权：复用 tuanzi-server-base 的 JWT 登录态，本地验签（见 `app/auth.py`），
  判定逻辑与其 `src/auth/jwt.strategy.ts` 逐字对齐

## 环境变量（systemd EnvironmentFile 注入，不进仓库）

| 变量 | 说明 |
|---|---|
| `JWT_SECRET` | **必填**，与 tuanzi-server-base 共享的 HS256 签名密钥；缺失服务拒绝启动 |
| `ANTHROPIC_API_KEY` | **Agent SDK 凭证**（按量计费，按 2026-02 条款合规路线）；缺失时 demo/生成会话清晰报错 |

## 本地起服务

```bash
cd service
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
export JWT_SECRET="<与 tuanzi-server-base 一致的密钥>"
.venv/bin/python -m app
```

## 跑测试

```bash
cd service && .venv/bin/python -m pytest tests/ -q
```

vendor 脚本回归（上游契约冒烟，见 `vendor/VENDOR.md`）：

```bash
cd service && node --test vendor/validate-course.test.mjs
```

## 端点

| 端点 | 鉴权 | 说明 |
|---|---|---|
| `GET /health` | 公开 | 探活 |
| `GET /api/me` | Bearer access token | 回显 sub，兼作鉴权链路自检 |

> 新端点一律注册到 `app/main.py` 的 `protected` 路由器（默认带 JWT 依赖）；
> 开公开端点必须站长明确同意，不要直接挂到 app 上。
