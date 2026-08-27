# 团子课堂 · 生成服务

创作者侧后端：驱动 teach-yourself-skill 在 CVM 上跑完整课程生产流程。
与门户同仓不同目录（`service/`），**门户零依赖红线不管这里**——服务自由选型但保持 KISS。

- 技术栈：Python（FastAPI + claude-agent-sdk）+ PyJWT
- 只绑 `127.0.0.1:9100`（写死在 `app/__main__.py`，不进配置），公网走 Nginx 反代；API key / 发布权限永不出网
- 前端：站长控制台是 `workbench/` SPA（Vue 3，2026-08 重建）——生产由本服务末尾 mount 直出
  `workbench/dist/`（SPA 路由回退 index.html，`/api`/`/preview`/`/health` 排除保 JSON 404）
- 登录：SPA `/login` 路由（全站唯一登录入口，受保护页 401 统一跳此、登后回跳原页），
  账号密码经 `POST /api/auth/login` 代理到 tuanzi-server-base 换 access token
- 鉴权：复用 tuanzi-server-base 的 JWT 登录态，本地验签（见 `app/auth.py`），
  判定逻辑与其 `src/auth/jwt.strategy.ts` 逐字对齐

## 环境变量（systemd EnvironmentFile 注入，不进仓库）

| 变量 | 说明 |
|---|---|
| `JWT_SECRET` | **必填**，与 tuanzi-server-base 共享的 HS256 签名密钥；缺失服务拒绝启动 |
| `ANTHROPIC_API_KEY` | Agent SDK 凭证的部署默认值；也可由控制台「Agent 连接配置」保存的加密页面配置覆盖 |
| `RUNTIME_CONFIG_ENCRYPTION_KEY` | 控制台保存 API Key 时的 **Fernet 加密主密钥**（URL-safe Base64）；仅放 `/etc/tuanzii-gen.env` 且 `chmod 600`，绝不经页面返回。生成：`.venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'` |
| `TUANZI_AUTH_BASE` | 登录代理目标（tuanzi-server-base 地址，**不带尾斜杠**，注意其有全局 `/api` 前缀）；缺省 `http://127.0.0.1:3000` |
| `DEV_LOGIN` | 仅本地开发：`=1` 时开放 `POST /api/auth/dev-token` 直签通道（sub=chief，24h）；**生产不配，配了等于开直签后门** |
| `DEMO_BASE_URL` / `DEMO_MODEL` | 可选，兼容端点演示场景（如 `https://api.deepseek.com/anthropic` + `deepseek-chat`）；不设则直连 Anthropic |
| `PORTAL_BASE_URL` | 可选，门户站基座（如 `http://localhost:8000` 本地 / 生产 `:9000`）；首页课程 tab 拼「打开课程」跳转链接用，不配则只展示课程信息不出链接 |

## 本地起服务

```bash
cd service
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.local.example .env.local   # 填值：JWT_SECRET 必填；DEV_LOGIN=1 开免密直通；key/兼容端点按需
./dev.sh                           # 从 .env.local 读环境变量起服务（只绑 127.0.0.1:9100）
```

> `.env.local` 已 gitignore（真密钥不落仓库）；`.env.local.example` 是纯占位符模板。
> 改 env 后重跑 `./dev.sh` 生效（进程不热读环境变量）。

## workbench SPA（站长控制台）

前端在仓库根 `workbench/`（Vue 3 + Vite + TS + naive-ui，无 Pinia）。本地开发两步：

```bash
cd service && ./dev.sh        # 1. 起后端（127.0.0.1:9100）
cd workbench && npm run dev   # 2. 起 vite dev（代理 /api 与 /preview → 9100）
```

也可以只起后端——服务末尾 mount 直出 `workbench/dist/`（生产同形态），访问
`http://127.0.0.1:9100/` 即是 SPA；dist 未构建时前端路由裸 404，API 不受影响。

**构建与提交纪律**：改前端后 `npm run build`（产 dist + 烙 `build-stamp.json`
源 commit sha），**dist 提交进 git**（`.gitignore` 对 `dist/` 全局限配、
`!workbench/dist/` 例外）——部署链 = CVM `git pull && systemctl restart tuanzii-gen`，
CVM 不装 node、绝不现场构建。dist 只进服务伺服，不进 `/var/www/tuanzii` web 根。

> stamp 的 `source_commit` 烙的是构建时 HEAD——「先构建后提交」流程下它比最终
> 落地 commit 差一跳（自引用鸡蛋问题，无解也不必解）；对账时配 `built_at`
> 按近似 sha 使用即可。

## 跑测试

```bash
cd service && .venv/bin/python -m pytest tests/ -q   # 96 个
cd workbench && npm run test                          # 24 个 vitest（前端单测 seam）
```

vendor 脚本回归（上游契约冒烟，见 `vendor/VENDOR.md`）：

```bash
cd service && node --test vendor/validate-course.test.mjs
```

## 端点

| 端点 | 鉴权 | 说明 |
|---|---|---|
| `GET /health` | 公开 | 探活 |
| `GET /{任意前端路由}` | 公开 | workbench SPA：`/`、`/login`、`/process/{id}`、`/course/new`、`/review/{id}`、`/gate/{id}` 等一律回退 `dist/index.html`；dist 资产命中直出（`SPAStaticFiles`，未知 `/api`·`/preview`·`/health` 排除保 JSON 404） |
| `GET /preview/{task_id}/{file_path}` | 公开 | 生成课预览（发布前创作者视角）：直出工作区渲染产物，白名单只放学生可见面（index/lessons/reference/assets，与 build.py 净化语义一致） |
| `POST /api/auth/login` | 公开 | 账号密码登录：代理 tuanzi-server-base 换 access token（凭证错 401 / 服务不可达 502） |
| `POST /api/auth/dev-token` | 公开（仅 DEV_LOGIN=1） | 本地开发直签 access token（sub=chief，24h）；未配置 404 |
| `GET /api/me` | Bearer access token | 回显 sub，兼作鉴权链路自检 |
| `GET /api/tasks` | Bearer access token | 默认任务列表；`?include_deleted=true` 才附带回收站任务（含重试来源） |
| `GET /api/tasks/{id}/events` | Bearer access token | 回放 JSON：任务状态 + 按 seq 保序全量事件 |
| `GET /api/tasks/{id}/events/stream` | Bearer access token | SSE 实时流：历史 → 增量 → 终态推 `end` 关流（空闲发 `: ping` 心跳保活） |
| `GET /api/tasks/{id}/questions` | Bearer access token | 提问列表 + 当前 open 挂起项 |
| `POST /api/tasks/{id}/questions/{qid}/answer` | Bearer access token | 站长答题：唤醒挂起的会话（updated_input 注入恢复） |
| `POST /api/demo/ask-session` | Bearer access token | 演示：起必触发提问的测试会话（重复起 409） |
| `POST /api/tasks/draft` | Bearer access token | 表单提交：建任务 + 后台 SDK 收敛 MISSION/SPEC 草案 |
| `POST /api/tasks/{id}/retry` | Bearer access token | 仅 failed：草案失败新建关联尝试；锁定后失败从原 checkpoint 续跑 |
| `POST /api/tasks/{id}/trash` | Bearer access token | 仅终态：移入七天回收站，日志与工作区暂不删除 |
| `POST /api/tasks/{id}/restore` | Bearer access token | 从回收站恢复到删除前状态 |
| `GET /api/tasks/{id}/draft` | Bearer access token | 回显草案（收敛完成前为空） |
| `PUT /api/tasks/{id}/draft` | Bearer access token | 在线编辑草案（收敛中/锁定后 409） |
| `POST /api/tasks/{id}/lock` | Bearer access token | 锁定任务定义（gate_mode 落库，返回过程页地址） |
| `GET /api/tasks/{id}/batches` | Bearer access token | 批次报告：各批质检/章节/NOTES 尾部 |
| `POST /api/tasks/{id}/batches/approve` | Bearer access token | 放行当前批：deferred → 续跑（全批完成落 generated） |
| `POST /api/tasks/{id}/batches/reject` | Bearer access token | 打回当前批：评语写 NOTES.md + checkpoint 回退 + 重做 |
| `POST /api/tasks/{id}/gate/scan` | Bearer access token | 两段式披露扫描（硬规则同步 + agent 复核后台）+ 强制 manual-review |
| `GET /api/tasks/{id}/gate` | Bearer access token | 闸门报告：命中清单 + 裁决进度 + agent 复核意见 |
| `POST /api/tasks/{id}/gate/decide` | Bearer access token | 命中逐条裁决（fix/remove/waive，豁免必须留证） |
| `POST /api/tasks/{id}/gate/pass` | Bearer access token | 放行：全部裁决完 → course.json status=approved（23 票发布消费） |
| `POST /api/tasks/{id}/publish` | Bearer access token | 发布生成课：限 gated 状态（闸门放行后）→ 工作区白名单转正 courses/<slug>/ → 发布原语 → 任务落 published |
| `POST /api/publish/{slug}` | Bearer access token | 通用发布口：手写课（源已在 courses/）同入口发布；未配置 SERVICE_WEB_ROOT/SERVICE_GIT_REMOTE 时 409（保险丝） |
| `GET /api/courses` | Bearer access token | 门户课程列表（首页课程 tab）：已发布 web 根 courses.json 优先，回落仓库根构建产物；透传 PORTAL_BASE_URL |
| `GET /api/settings/prompts` | Bearer access token | Agent 提示词列表：生效值 + 代码默认 + 覆盖状态 + 必需占位符（Agent 设置页数据源） |
| `PUT /api/settings/prompts/{name}` | Bearer access token | 覆盖/恢复某条提示词：value 非空字符串落覆盖（settings 表），null 恢复默认 |
| `GET /api/settings/runtime` | Bearer access token | Agent 连接配置：只返回 API Key 状态/掩码与有效路由，绝不返回明文 |
| `PUT /api/settings/runtime` | Bearer access token | 保存 API Key（Fernet 密文）与兼容端点/模型；密钥字段可省略以保留，`clear_api_key=true` 移除页面覆盖；仅影响后续新会话 |

> 新端点一律注册到 `app/main.py` 的 `protected` 路由器（默认带 JWT 依赖）；
> 开公开端点必须站长明确同意，不要直接挂到 app 上。
>
> 事件 payload 约定：`ch`（章号）与 `phase`（六阶段之一）是过程页泳道的消费字段，
> 生成侧（20/21 号票）写入事件时带上。
>
> 回收站清理由服务启动与任务列表读取触发：删除满七天后，只清理确认位于
> `workspaces/` 受管根目录内的工作区及其任务记录；已发布课程目录不受影响。

## 生产部署（24 号票）

```bash
# CVM 上一次性装机（装 Nginx/站点/防火墙/venv/systemd 全自动）
bash service/deploy/bootstrap.sh
# 填 /etc/tuanzii-gen.env（ANTHROPIC_API_KEY + JWT_SECRET），然后
systemctl start tuanzii-gen   # 日志：journalctl -u tuanzii-gen -f
```

- 服务只绑 `127.0.0.1:9100`（代码不变量），公网走 Nginx 反代 `:9200`（SSE 关缓冲+长超时）
- 发布目标必须显式配置（防本地误发真 push 到 origin）：`/etc/tuanzii-gen.env` 追加
  `SERVICE_WEB_ROOT=/var/www/tuanzii` 与 `SERVICE_GIT_REMOTE=origin`（未配置时发布 API 409 报错）
- deploy.sh 已退休：装机归 bootstrap、发课走服务发布口（见仓库根 README 部署章节）

## 已知限制（兼容端点场景）

- **挂起中崩溃的 resume**：崩溃发生在 AskUserQuestion 挂起中途时，会话历史里有
  未闭合的 tool_use，DeepSeek 官方 Anthropic 兼容层对这种历史重放返回 403
  （Anthropic 正路 CLI 会自行补齐，不受此限）。服务侧的持久化/扫描/调度/状态机
  在两种后端下均已实证（见 18 号票演练记录）。

## 边界说明

- **deferred 任务的 resume 入口**在批次验收流（21 号票）——批次挂起等站长审核，
  审完由验收动作触发 resume；本票（18）只落了 defer 状态机与 running 任务崩溃
  恢复，`tasks_needing_attention` 类站长待办查询随验收页一起上。
- **任务级状态变化**（created→running→deferred→…）经回放 JSON 的 `task` 字段与
  SSE `end` 帧可见；批次粒度的状态进事件流由 20/21 号票随 checkpoint 写入。

## 样例事件源（过程页体验）

```bash
cd service
.venv/bin/python seed_sample_events.py         # 一次性灌入 → 打开过程页看回放
.venv/bin/python seed_sample_events.py --live  # 逐条落库 → 开着过程页看实时流
```

过程页地址：`http://127.0.0.1:9100/process/sample-demo`（需 access token；seed
脚本会在设置了 `JWT_SECRET` 的环境里现签一个体验 token 打印出来）。
