# 服务自身部署形态：仓库拓扑 / 常驻方式 / 暴露与鉴权

Type: grilling
Status: resolved

## Question

生成服务这个软件本体怎么落到 CVM 上跑起来？三个面：

1. **仓库拓扑**：服务代码（FastAPI + vendored skill）跟门户 repo 什么关系——单 repo（并进门户 repo）还是双 repo（独立）？
2. **常驻方式**：systemd / docker / nohup？
3. **暴露与鉴权**：UI 怎么对外，怎么挡住非站长（这服务能烧钱、持 API key、能改 web 根，是高价值目标）？

（本 ticket 是消解 [10](10-grilling-build-deploy-integration.md) 过程中从「服务如何部署」浮现的新面——独立于「课程产物怎么进 build/deploy」，故单开。）

## Answer

三面全部敲定：

### 1. 仓库拓扑 = 单 repo（服务并进门户 repo）

服务代码放门户 repo 的一个子目录（如 `service/`）。CVM 上**一个 git clone** 同时是「服务工作区 + 发布源 + 课程源」，一次 `git pull` 更新服务代码 + 课程源 + build.py。

- `build.py` 把 `service/` 列进跳过清单（跟 `quality/`、`workspace/`、`.teach-yourself-*` 同类），门户 `dist/` 纯净度不受影响。
- 推翻双 repo：单人门户，双 repo 那点「洁癖」换来两套 clone/pull/凭证的持续摩擦，不值。06 当年说「vendor skill 进服务仓库」没锁死跟门户 repo 的物理关系，此处用单 repo 收口——vendored skill（含 render.mjs + validate-course.mjs）就落在 `service/` 下。

### 2. 常驻方式 = systemd unit

OpenCloudOS 9 是 RHEL 系、systemd 原生：开机自启、崩溃重拉、日志进 journald、`EnvironmentFile=` 注入 API key + JWT_SECRET，全白送。

- 淘汰 docker（单人自用还要驮 Node 运行时 + skill，镜像累赘，过度工程）；淘汰 nohup/tmux（不抗重启）。
- Python 依赖走 venv（pip 装，不碰系统 Python）；Node 运行时驮 render.mjs + validate-course.mjs（08 定）。

### 3. 暴露与鉴权 = Nginx 反代公网 + 复用 tuanzi-server-base 的 JWT（本地验签）

站长要「UI 服务器公网可访问 + 登录鉴权」。复用现成的 `tuanzi-server-base`（NestJS，同机跑）那套登录，**不自造鉴权**。

```
公网 ──Nginx反代──▶ 生成服务(FastAPI, 绑 127.0.0.1)
                     每个受保护请求:
                       1. 取 Authorization: Bearer <jwt>
                       2. PyJWT 用 JWT_SECRET 本地验签(HS256) + 验 exp
                       3. 断言 payload.type == "access"（挡 refresh token 冒充）
                       4. 过 → 放行；否则 401
                     API key / 发布权限锁死在服务进程内,永不出网
```

**从 tuanzi-server-base 源码查明的鉴权事实（决定 Python 端实现）：**

- 算法 = **HS256**（`@nestjs/jwt` 默认，对称密钥）。Python 端 `PyJWT` 一行 `jwt.decode(token, JWT_SECRET, algorithms=["HS256"])` 即可**本地验签，无需回调 Nest 服务**。
- payload 极简：`{ sub: userId, type: "access" }`（源 `src/auth/auth.service.ts` 的 `TokenPayload`）。
- 只需两条校验：① 验签过 + 未过期（`ignoreExpiration:false` 已强制）；② `type === "access"`——与 Nest 自己 `src/auth/jwt.strategy.ts` 的检查逐字对齐。
- access token TTL 默认 7200s（2h），refresh 604800s（7d）；续期走现成 `POST /auth/refresh`。登录走现成 `POST /auth/login` 拿 `{accessToken, refreshToken, expiresIn}`。
- **授权边界**（站长已定「只开登录不开注册」）：能签出 access token 的就是站长本人 → **验签通过即授权**，payload 的 `sub` 无需比对（单用户，不存在第二个合法主体）。

**唯一要对齐的秘密**：生成服务与 tuanzi-server-base **共享同一个 `JWT_SECRET`**（环境变量注入，两边一致）——这是本地验签成立的前提。

### 落地要点（传给实施 spec）

- 门户 repo 新增 `service/` 子目录；build.py 跳过清单 +1。
- systemd unit 两个 EnvironmentFile 关键项：`ANTHROPIC_API_KEY`（06）、`JWT_SECRET`（与 tuanzi-server-base 一致）。
- Nginx 新增一个 server/location 反代到生成服务的本地端口；生成服务只绑 `127.0.0.1`。
- 腾讯云安全组：若 UI 走独立公网端口，需人工放行（同门户 9000 的老规矩，CLAUDE.md 已载）。
