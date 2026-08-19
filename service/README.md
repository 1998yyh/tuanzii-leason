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
| `DEMO_BASE_URL` / `DEMO_MODEL` | 可选，兼容端点演示场景（如 `https://api.deepseek.com/anthropic` + `deepseek-chat`）；不设则直连 Anthropic |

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
| `GET /process/{task_id}` | 壳公开（数据全在 API 护门后） | 实时过程页（B 单流时间线 + C 章节泳道混搭） |
| `GET /api/me` | Bearer access token | 回显 sub，兼作鉴权链路自检 |
| `GET /api/tasks/{id}/events` | Bearer access token | 回放 JSON：任务状态 + 按 seq 保序全量事件 |
| `GET /api/tasks/{id}/events/stream` | Bearer access token | SSE 实时流：历史 → 增量 → 终态推 `end` 关流（空闲发 `: ping` 心跳保活） |
| `GET /api/tasks/{id}/questions` | Bearer access token | 提问列表 + 当前 open 挂起项 |
| `POST /api/tasks/{id}/questions/{qid}/answer` | Bearer access token | 站长答题：唤醒挂起的会话（updated_input 注入恢复） |
| `POST /api/demo/ask-session` | Bearer access token | 演示：起必触发提问的测试会话（重复起 409） |
| `GET /course/new` | 壳公开 | 开课表单页（19 号票） |
| `POST /api/tasks/draft` | Bearer access token | 表单提交：建任务 + 后台 SDK 收敛 MISSION/SPEC 草案 |
| `GET /api/tasks/{id}/draft` | Bearer access token | 回显草案（收敛完成前为空） |
| `PUT /api/tasks/{id}/draft` | Bearer access token | 在线编辑草案（收敛中/锁定后 409） |
| `POST /api/tasks/{id}/lock` | Bearer access token | 锁定任务定义（gate_mode 落库，返回过程页地址） |
| `GET /review/{id}` | 壳公开 | 批次验收页（21 号票） |
| `GET /api/tasks/{id}/batches` | Bearer access token | 批次报告：各批质检/章节/NOTES 尾部 |
| `POST /api/tasks/{id}/batches/approve` | Bearer access token | 放行当前批：deferred → 续跑（全批完成落 generated） |
| `POST /api/tasks/{id}/batches/reject` | Bearer access token | 打回当前批：评语写 NOTES.md + checkpoint 回退 + 重做 |
| `GET /gate/{id}` | 壳公开 | 发布闸门页（22 号票） |
| `POST /api/tasks/{id}/gate/scan` | Bearer access token | 两段式披露扫描（硬规则同步 + agent 复核后台）+ 强制 manual-review |
| `GET /api/tasks/{id}/gate` | Bearer access token | 闸门报告：命中清单 + 裁决进度 + agent 复核意见 |
| `POST /api/tasks/{id}/gate/decide` | Bearer access token | 命中逐条裁决（fix/remove/waive，豁免必须留证） |
| `POST /api/tasks/{id}/gate/pass` | Bearer access token | 放行：全部裁决完 → course.json status=approved（23 票发布消费） |

> 新端点一律注册到 `app/main.py` 的 `protected` 路由器（默认带 JWT 依赖）；
> 开公开端点必须站长明确同意，不要直接挂到 app 上。
>
> 事件 payload 约定：`ch`（章号）与 `phase`（六阶段之一）是过程页泳道的消费字段，
> 生成侧（20/21 号票）写入事件时带上。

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
