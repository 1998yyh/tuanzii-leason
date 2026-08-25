# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 身份定义

- **角色**: 「团子课堂」工程师——课程门户站 + 课程生成服务，同仓双区
- **门户区（仓库根）**: 原生 HTML/CSS/JS（零框架零依赖）+ `build.py`（Python 3 标准库，无第三方包）
- **服务区（`service/`）**: Python ≥3.10 · FastAPI + claude-agent-sdk + PyJWT（`requirements.txt` 顶层依赖精确锁定）——驱动 teach-yourself-skill 在 CVM 上自动生产课程。**门户零依赖红线不管这里**，但保持 KISS
- **工作台区（`workbench/`）**: Vue 3 + Vite + TypeScript SPA——站长控制台（2026-08 重建，取代旧页面壳）。dev 走 vite 代理，生产由 FastAPI 末尾 mount 直出 `dist/`（SPA 路由回退 index.html）；`dist/` 提交进 git，CVM 不装 node
- **项目描述**: 门户索引 `courses/` 下的真实课程，对访客可见（Nginx :9000 直出 web 根）；生成服务是创作者侧后端（Nginx :9200 反代 → 127.0.0.1:9100），从开课表单一路跑到闸门、发布上架

## 可执行命令

门户区（仓库根）：

```bash
python3 build.py                  # 构建：重新生成 courses.json + 净化 dist/（改任何课程文件后必跑）
cd dist && python3 -m http.server 8000   # 本地预览（必须走 HTTP，fetch courses.json 在 file:// 下会挂）
```

服务区（cwd = `service/`，venv 已建在 `service/.venv/`）：

```bash
./dev.sh                                         # 本地起服务（读 .env.local，模板 .env.local.example；只绑 127.0.0.1:9100）
.venv/bin/python -m pytest tests/ -q             # 服务测试（96 个，TestClient + tmp 目录 + 本地裸仓）
node --test vendor/validate-course.test.mjs      # vendor 脚本回归（上游契约冒烟）
```

工作台区（cwd = `workbench/`，node_modules 已装）：

```bash
npm run dev        # vite dev（代理 /api 与 /preview → 127.0.0.1:9100，后端由 dev.sh 起）
npm run build      # 产 dist/ + 烙 build-stamp.json（源 commit sha 对账凭据）——改前端后必跑并提交 dist
npm run test       # vitest 单测（24 个：auth 三模块 + useEventStream）
npm run typecheck  # vue-tsc 严格类型检查
```

部署（生产，⚠️ 需先询问）：

```bash
bash service/deploy/bootstrap.sh   # CVM 上一次性装机（root 跑一次，全自动）
systemctl restart tuanzii-gen      # 服务代码更新后重启（CVM 上 git pull 之后）
```

没有 CI——**验证 = build.py 看警告 + http.server 浏览器核对（门户）/ pytest 全绿（服务）**。

## 核心架构一：构建净化链路（门户区）

「源目录 → dist/」的净化拷贝，跨 `build.py` + `.gitignore` 两个文件：

```
courses/<slug>/
├── course.json        ← 判定标准：有它 = 一门课（build.py 扫描入口）
├── index.html         ← 课程目录页（成品）
├── lessons/*.html     ← 课时成品（*.md 是源稿，不拷不进 dist）
├── reference/*.html   ← 学生可见参考资料（同 lessons 规则，只拷 HTML）
├── assets/            ← course.css + course.js + mermaid.min.js（整目录拷）
├── quality/ workspace/ .teach-yourself-*   ← 副产物：git 忽略 + dist 跳过
        │
        ▼  python3 build.py
courses.json（根目录，生成物）→ dist/（净化产物）→ 发布原语拷进 web 根
```

关键文件映射：

| 文件 | 职责 |
|---|---|
| `build.py` | 扫 `courses/*/course.json` 生成 `courses.json`（slug 字母序）；坏课（JSON 坏/缺 title/缺 index.html）跳过报警不崩 |
| `portal.js` | 门户渲染：fetch `courses.json` → 卡片网格；封面图标=标题首字，颜色=slug 哈希（JS 端算，course.json 无 icon/color 字段） |
| `deploy/nginx-tuanzii.conf` | 门户站点模板，`__LISTEN_PORT__`/`__WEB_ROOT__` 占位符由 **bootstrap.sh** sed 替换 |
| `service/app/publish.py` | 发布原语纯函数核（见架构二）——dist/ 进 web 根的唯一通路 |

## 核心架构二：课程生成生产线（服务区）

```
站长 → /course/new 表单 → POST /api/tasks/draft（SDK 会话收敛 MISSION/SPEC 草案）
  → 在线编辑草案 → POST .../lock（gate_mode=auto/batch 落库，auto 锁定即点火）
  → PLAN 会话产 course.json（章列表唯一来源）
  → batch_loop 批次循环（4 章/批：写作会话产 lessons/*.md → vendor 管线 render+validate
    → 退出码三态分流：PASS 放行进下批 / REJECT 打回返工 / ERROR 转人工；同批 3 轮不过转人工）
  → batch 模式每批 deferred 挂起，站长在 /review/{id} 放行（续跑）或打回（评语进 NOTES.md）
  → 全批完成 status=generated → /gate/{id} 披露扫描（硬规则同步 + agent 复核后台）
  → 逐条裁决（fix/remove/waive，豁免必须留证）→ gate/pass（course.json status=approved）
  → publish：工作区白名单转正 courses/<slug>/ → build.py 净化
    → staging 目录 + 两次原子 rename 切 web 根 → git commit+push 回 origin
    → 门户 :9000 访客可见
```

关键文件映射：

| 文件 | 职责 |
|---|---|
| `service/app/main.py` | 应用工厂 + 全部端点（单文件）；**新端点一律注册进 `protected` 路由器**（默认 JWT 依赖）；`TERMINAL_STATUSES` 是终态词表唯一真相源（前端不自带词表）；末尾 `SPAStaticFiles` 兜底 mount——SPA 路由回退 index.html，`/api`/`/preview`/`/health` 排除保 JSON 404 |
| `service/app/driver.py` | ClaudeSDKClient 封装（**禁用 `query()`**——不支持 interrupt）；事件泵落库、ANTHROPIC_API_KEY 注入、max_turns + max_budget_usd 预算双保险、整会话 asyncio 超时兜底 |
| `service/app/store.py` | SQLite 事件库（gen.db）：任务 + 事件 + 提问 + settings（站长配置），seq 保序；崩溃续跑凭 session_id resume |
| `service/app/prompts.py` | Agent 提示词注册表（DRAFT/PLAN/WRITE_BATCH/RESUME_FALLBACK）：代码默认 + settings 表覆盖双层；`render_prompt` 校验必需占位符，覆盖模板翻车回落默认并警告 |
| `service/app/batch_loop.py` | 批次生成循环；checkpoint 记已完成批，失败从批次头重跑而非整课重来 |
| `service/app/pipeline.py` | vendor 渲染+校验管线编排（render.mjs → validate-course.mjs） |
| `service/app/publish.py` | 发布原语：build_cmd/web_root/git_remote **三依赖全注入**，测试用 tmp 目录 + 裸仓完整跑通，不碰真生产；幂等（无变更跳过 commit，push no-op） |
| `service/app/auth.py` | JWT 本地验签，判定逻辑与 tuanzi-server-base `src/auth/jwt.strategy.ts` **逐字对齐** |
| `service/app/disclosure.py` | 披露扫描硬规则（内部黑话/私有路径/质检痕迹） |
| `workbench/` | 站长控制台 SPA（Vue 3 + Vite + TS + naive-ui，无 Pinia）：auth 三模块（token/fetch/guard——401 先 clearToken 再跳登录）+ `useEventStream`（fetch 流 `\n\n` 拆帧，**禁 EventSource**——不能带 Authorization 头）+ 九路由八页（Login + 一级四 + 详情三 + 通配重定向）；Guardnet token 单源（naive-ui overrides 与 :root CSS 变量两路消费）；`dist/` 提交进 git（CVM git pull 即上线） |
| `service/vendor/` | vendor 自 teach-yourself-skill 上游（版本凭据 = sha256 + 拷贝日期，同步流程见 VENDOR.md） |

## 编码规范

门户区（从代码中观察到的实际约定）：

- **注释语言**: 全项目中文注释，新代码保持一致
- **课程页共用资产**: 每门课所有课时共享 `assets/course.css` 和 `assets/course.js`——改样式/交互**只改这两个文件**，15+ 节课全生效，**绝不逐个改课时 HTML**（**改完还要同步 `service/vendor/assets-template/`**，否则生成课工作区预置的是旧版）
- **课时 HTML 尾部固定两件套**:
  ```html
  <script>mermaid.initialize({ startOnLoad: true, theme: "dark" });</script>
  <script src="../assets/course.js" defer></script>
  ```
  新增课时页必须带上，mermaid 主题固定 `dark`（render.mjs 的 vendor delta 已把第二件补进模板，见 VENDOR.md）
- **course.js 渐进增强**: 无 JS 时 `pre.code` 自带卡片样式兜底，JS 只负责包装增强——新功能遵循同一原则（禁 JS 不碍事）
- **视觉系统**: Guardnet 暗黑风，纯黑底 `#000` + 冰蓝 accent `#8fb1ff`，门户 `portal.css` 与课程页 `course.css` 各自内联同一套 token（KISS，未抽公共文件）——**改 token 要两处同步**
- **build.py 风格**: 类型注解 + 中文 docstring + 中文终端输出（✅/⚠️/📦 emoji 前缀），新增输出沿用同一格式

服务区：

- **模块级中文 docstring 开头**，说清职责与边界（每个 `app/*.py` 都有，照抄这个格式）；类型注解全覆盖（`from __future__ import annotations`）
- **事件 payload 约定**: `ch`（章号）与 `phase`（六阶段之一）是过程页泳道的消费字段，生成侧写事件时必须带上
- **后台会话失败一律落终态**（failed）——否则 SSE 对该任务永不关流；任何 `asyncio.create_task` 走 `hold_background` 持引用防 GC
- **HTTP 语义分明**: 状态冲突一律 409 + 中文 detail；参数错 422；不存在 404
- **服务 print 用 emoji 前缀**（❌ 失败 / ♻️ 恢复），与 build.py 同一风格

## 三层边界模型

### ✅ 必须执行
- 改完任何课程文件（含 lessons/reference/assets/course.json）**必跑 `python3 build.py`** 再预览或发布
- 改完服务区代码**必跑 `cd service && .venv/bin/python -m pytest tests/ -q`** 全绿再收工
- 服务端新端点一律挂 `protected` 路由器；事件写入带 `ch`/`phase`；任务状态变更同步维护 `TERMINAL_STATUSES`
- vendor 上游同步：先跑 `node --test vendor/validate-course.test.mjs` 回归 → 重套 render.mjs vendor delta → 用 `courses/rag/` 做渲染快照核对 → 更新 VENDOR.md 的 sha256 与日期
- 新课程上线（手写课）= `courses/<slug>/` 备好三件套跑 build.py，**不需要改任何门户代码**

### ⚠️ 需先询问
- `bash service/deploy/bootstrap.sh`、`systemctl` 操作 tuanzii-gen（动生产服务器）
- 修改 `courses/*/assets/course.css` / `course.js`（一改全课程生效，且牵连 vendor 模板）
- 开公开端点（SPA 壳与 /health 之外的公开面必须站长明确同意）
- 删除课程内容或整个课程目录
- 一切 git 提交/分支/推送操作（用户没主动要求就不做；**服务发布口的自动 commit+push 除外——那是它的职责**）

### ❌ 禁止操作
- **禁止手改 `courses.json`**（build.py 生成物）**和门户 `dist/`**（每次构建整个删了重建）；`workbench/dist/` 同理只由 `npm run build` 产（但它**提交进 git**——CVM 不装 node，dist 即部署物）
- **禁止提交**: `deploy.env`（旧 rsync 时代遗物，含密码）、门户 `dist/`、`service/gen.db`、`service/workspaces/`、`service/.venv/`、`workbench/node_modules/`、`service/.env.local`（真密钥，`.env.*` 通配已压，example 模板除外）（全在 .gitignore，别 `-f` 强加）
- **禁止把副产物塞进 dist/**：`quality/`、`workspace/`、`.teach-yourself-*`、`lessons/*.md`
- **禁止引框架/构建工具进门户区**（React/Vue/npm 等）——门户红线零依赖纯原生
- **禁止用 iframe 嵌课程页**——点卡片就是整页跳转，返回靠浏览器后退
- **禁止把服务监听地址改成 0.0.0.0 或做成可配**——「只绑 127.0.0.1:9100、公网走 Nginx 反代」是写死在 `app/__main__.py` 的安全不变量，API key/发布权限永不出网
- **禁止拆发布目标的 409 保险丝**——`SERVICE_WEB_ROOT`/`SERVICE_GIT_REMOTE` 未配置时发布 API 必须 409，防本地误发真 push 到 origin
- **禁止在服务器上手动往 `/var/www/tuanzii` 放东西**——web 根只有生成服务一个写入者，发布走 staging 原子切换，手放的文件下次发布就被抹掉
- **禁止在 SDK 会话里用 `query()`**（不支持 interrupt，挂起提问全靠 ClaudeSDKClient）
- **JWT_SECRET 不得进仓库/代码/日志**——只在 `/etc/tuanzii-gen.env`（chmod 600），与 tuanzi-server-base 共享；缺失时服务构造期拒启，这是特性不是 bug

## 测试要求

- **服务区**: `cd service && .venv/bin/python -m pytest tests/ -q`（96 个；TestClient + tmp 目录 + 本地裸仓，不碰真生产）
- **工作台区**: `cd workbench && npm run test`（24 个 vitest：auth 三模块 + useEventStream + theme token 单测 seam——与 pytest HTTP seam 构成双 seam 闭环）
- **vendor 契约**: `cd service && node --test vendor/validate-course.test.mjs`（上游脚本冒烟）
- **门户区**: 无测试框架——验证 = `build.py` 警告 + `cd dist && python3 -m http.server 8000` 浏览器核对
- **driver.py 薄封装按决策不单测**，由 `demo_session.py` 实弹验证（见模块 docstring）

## 部署环境特殊规范

目标机：腾讯云 CVM · OpenCloudOS 9（RHEL 系，用 `dnf`）。**双站点模型（2026-08 起）**：

| 站点 | 端口 | 形态 |
|---|---|---|
| 门户静态站 | 9000 | Nginx 直出 `/var/www/tuanzii`（`deploy/nginx-tuanzii.conf`） |
| 生成服务 | 9200 | Nginx 反代 → 127.0.0.1:9100（`service/deploy/nginx-tuanzii-gen.conf`，SSE 关缓冲+长超时） |

- **deploy.sh 已退休（2026-08）**：跨机 rsync 推送被「CVM 单一发布口」取代——repo 在 CVM 有 clone（默认 `/opt/tuanzii-leason`），git 是两机对账底座，web 根只有生成服务一个写入者
- **workbench 上线零构建**：`workbench/dist/` 提交进 git（带 `build-stamp.json` 源 sha 对账凭据），CVM `git pull && systemctl restart tuanzii-gen` 即上线——CVM 不装 node，绝不现场构建
- **发课零手动命令**：网页/API 触发发布原语（build → staging 原子切 web 根 → git commit+push）；手写课 = Mac `git push` → CVM `git pull` → 调 `POST /api/publish/{slug}`
- **云安全组是手动操作**：入站 **TCP 9000 与 9200** 都要人去腾讯云控制台点，bootstrap 只能改机内 firewalld/SELinux，部署后打不开先查这里
- **密钥文件** `/etc/tuanzii-gen.env`（chmod 600，systemd EnvironmentFile 注入）：`JWT_SECRET`（必填，缺了拒启）、`ANTHROPIC_API_KEY`、`SERVICE_WEB_ROOT`、`SERVICE_GIT_REMOTE`；可选 `DEMO_BASE_URL`/`DEMO_MODEL`（兼容端点演示）；`DEV_LOGIN=1` 仅限本地开发（生产不配，配了等于开直签后门）
- **服务重启即恢复**：启动扫描自动 resume 未完成任务（`supervisor.scan_and_dispatch`，凭 session_id）
- **Nginx 默认 server 冲突**：OpenCloudOS 自带 nginx.conf 内嵌 listen 80 server，bootstrap 会整段注释（打 `tuanzii-default-server-disabled` 标记），改 Nginx 配置时别还原它

## 文档同步

- `README.md` —— 门户快速开始 + 部署总览（改构建/部署流程时同步）
- `service/README.md` —— 服务端点表、环境变量、已知限制（改端点/环境变量时同步）
- `workbench/README.md` —— 控制台命令、构建部署纪律、关键设计指针（改前端工程结构/纪律时同步）
- `CONTEXT.md` —— 领域语言表（新术语/术语义变时同步）
- `docs/` —— 设计文档区（索引在 `docs/README.md`）：`adr/` 是**生效中**的架构决策，改对应代码前先读；`workbench-rebuild-plan.md` 与 `research/` 为已落地留档
- `issues/` —— wayfinder 工单档案（索引在 `issues/README.md`）：workbench 重建 18 票全 closed，仅历史追溯；新工作另起票
- `service/vendor/VENDOR.md` —— vendor 版本凭据与同步流程（同步上游时更新 sha256 + 快照核对记录）
- `HANDOFF.md` —— **已退役**（文首有退役头），记录的配色（青绿 #2dd4bf）与 rsync 部署均已被取代，仅作决策历史参考

---
**版本**: v2.2
**最后更新**: 2026-08-24
