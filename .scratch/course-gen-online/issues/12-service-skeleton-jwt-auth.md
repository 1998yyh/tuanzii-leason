# 12 — 服务骨架与 JWT 验签护门

Type: ticket
Status: ready-for-agent
Blocked by: 无 —— 可立即开始

## 要构建什么

生成服务的第一块地基：一个只绑 `127.0.0.1` 的 FastAPI 应用（落在门户 repo 的 `service/` 子目录，单 repo 拓扑），配上从 tuanzi-server-base 复用的 JWT 登录态——站长拿现有登录端点签发的 access token 访问服务任何受保护端点，服务用共享 `JWT_SECRET` 本地 PyJWT 验签放行；其余一切请求 401。健康检查端点公开，供后续 systemd/Nginx 探活。跑一次 build.py 确认 `service/` 天然不进 dist/（build.py 白名单拷贝机制保证，一行不改）。

## 验收标准

- [ ] `service/` 目录就位：venv + 依赖清单（fastapi / uvicorn / claude-agent-sdk / pyjwt），应用绑 `127.0.0.1`
- [ ] `verify_access_token` 判定逻辑与 tuanzi-server-base 的 jwt.strategy.ts 逐字对齐，以下来自 spec 的决策伪代码为准（来源：spec.md 服务部署与鉴权节）：
  ```
  verify_access_token(token):
    payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])   # 验签 + 默认 ignoreExpiration:false 即验 exp
    assert payload["type"] == "access"                              # 挡 refresh token 冒充
    return payload["sub"]                                           # 单用户，sub 无需比对；验签过即授权
  # 任一步失败 → 401
  ```
- [ ] Seam 3 测试四类全过（共享 `JWT_SECRET` 现签测试 token，不碰 Nest、不碰网络）：合法 access 放行且返回 sub / 过期 token 401 / refresh token（type 非 access）401 / 签名错 401
- [ ] `/health` 公开；其余端点默认挂 JWT 依赖受保护
- [ ] 跑 build.py 后断言 dist/ 内无 `service/`（白名单机制天然保证，build.py 零改动）
- [ ] `JWT_SECRET` 走环境变量注入，不进仓库
- [ ] 中文注释贯穿
