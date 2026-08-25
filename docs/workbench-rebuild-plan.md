# 服务区控制台前端重建方案（定稿）

- **日期**：2026-08-24 · **关联 ticket**：`issues/0007-console-rebuild-plan-final.md`（地图：`issues/0001`）
- **性质**：地图终点交付物。站长签字 = `issues/0001` 地图关闭；施工（实现 + 切换）另起旅程。
- **结论来源**：[0002 基线](../../issues/0002-console-rebuild-baseline.md) · [0003 路由表](../../issues/0003-spa-route-table.md) · [0004 Naive UI 调研](naive-ui-console-fit.md) · [0005 伺服部署调研](spa-serving-deploy-path.md) · [0006 原型验收](../../issues/0006-console-layout-prototype.md)

---

## 0. 地图结论一句话汇总

| 票 | 结论 |
|---|---|
| 0002 | Vue 3 + Vite + TS + Vue Router + Naive UI（无 Pinia）；Guardnet token 单源；FastAPI 伺服；token 躺 localStorage；big-bang 切换 |
| 0003 | 九条 SPA 路由（一级四菜单 + 详情页三 + login + 通配重定向）；守卫/fetchAuth/SSE 等价过继 auth.js 语义 |
| 0004 | Naive UI 够用：rowSpan/render/指标列官方 API 直给；token 经 GlobalThemeOverrides 灌入；实测 194 KB gzip、零 CSS 产物 |
| 0005 | SPAStaticFiles 子类 404 回退（`/api`/`/preview`/`/health` 排除）+ 末尾 `app.mount("/")`；vite dev 代理开发；dist 提交 git 部署零改动 |
| 0006 | C2 骨架 + 一级四菜单（📚课程/📋任务/✚新建/⚙️设置）站长验收通过；资产 `.scratch/console-proto/`（即弃，只作参考） |

**四 tab 改造的增量吸收**（0003/0006 已对齐）：首页已从「任务列表单页」演进为「课程/任务/新建/设置四工作区」，后端数据端点 `/api/courses`、`/api/settings/prompts` 已上线——SPA 直接复用，**施工期后端零新增端点**。

**命名与位置拍板（2026-08-24）**：前端工程定名 workbench（对齐首页「站长工作台」自称，消 devtools console 歧义联想），目录定点仓库根 `workbench/`（与 `service/` 同级——初稿曾定 `service/workbench/`，施工启动时站长改拍同级）；早期地图/调研文档里的 `console` 字样一律按 `workbench` 读。

---

## 1. 脚手架与目录位置

```
workbench/                     ← workbench 应用根（仓库根，与 service/ 同级；0005 调研曾定点 service 下，施工启动时改拍同级）
├── package.json / vite.config.ts / tsconfig.json
├── index.html
├── dist/                        ← vite build 产物，提交进 git（见 §6）
└── src/
    ├── main.ts                  ← n-config-provider(darkTheme + overrides + zhCN) + router
    ├── App.vue
    ├── router.ts                ← §2 路由表 + 守卫
    ├── theme/
    │   ├── tokens.ts            ← 唯一真相源（与门户 portal.css 同名同值）
    │   ├── overrides.ts         ← tokens → GlobalThemeOverrides
    │   └── css-vars.ts          ← tokens → :root CSS 变量（手写元素用）
    ├── auth/
    │   ├── token.ts             ← token 读写 + safeNext（等价 auth.js）
    │   ├── fetch.ts             ← fetchAuth（401 清 token 跳登录）
    │   └── guard.ts             ← router.beforeEach 路由守卫
    ├── sse/
    │   └── useEventStream.ts    ← 过程页流订阅 composable（见 §4.2）
    ├── api/                     ← 各域 API 薄封装（纯 fetchAuth 调用，无状态）
    ├── components/
    │   └── ConsoleShell.vue     ← C2 共享骨架（侧导航四菜单 + 顶栏 + 内容区）
    └── pages/
        ├── LoginPage.vue        ← 壳外独立
        ├── CoursesPage.vue      ← 📚 /
        ├── TasksPage.vue        ← 📋 /tasks
        ├── CourseFormPage.vue   ← ✚ /course/new（?task= 带参编辑）
        ├── SettingsPage.vue     ← ⚙️ /settings
        ├── ProcessPage.vue      ← /process/:id（组件拆分见 §10）
        ├── ReviewPage.vue       ← /review/:id
        └── GatePage.vue         ← /gate/:id
```

参考实现：`.scratch/console-proto/` 的结构与组件写法可对照，**代码不直接提升**（原型纪律）——页面实现逐页正经重写。

## 2. 路由表与信息架构

按 [0003 resolution](../../issues/0003-spa-route-table.md) 执行，此处不再重复。要点回顾：九条路由；`/api`、`/preview`、`/static`、`/health` 前缀路由不认领；详情页高亮归位 `/tasks`；`/preview/{id}/` 与门户链接一律新窗口外链。

## 3. token 单源方案（0004 §1.4 定型）

- `tokens.ts` 一份数据两路消费：naive 组件走 `overrides.ts`（GlobalThemeOverrides），手写元素（徽章、radial-glow 背景）走 `css-vars.ts` 注入 `:root`——与门户 `portal.css` 同名同值，皮肤零漂移。
- **派生色坑必须遵守**：`primaryColor` 的 hover/pressed 不自动重算，三态（`#8fb1ff`/`#b7caff`/`#6f93e8`）在 token 源显式给齐（原型 `tokens.ts` 已带此三态，直接沿用）。
- 组件内读回 naive 变量用官方 `useThemeVars()`。

## 4. 认证与 SSE 过继（0002 #7/#8 落成设计）

### 4.1 认证（等价 auth.js，token key 不变 = `tuanzii_token`）

```ts
// auth/token.ts
export const getToken = () => localStorage.getItem('tuanzii_token') ?? ''
export const setToken = (t: string) => localStorage.setItem('tuanzii_token', t)
export const clearToken = () => localStorage.removeItem('tuanzii_token')
// safeNext：只收 / 开头且非 //（防开放重定向），非法回 '/'

// auth/fetch.ts —— fetchAuth：自动 Bearer；401 清 token → /login?next=<fullPath>，
// 抛 handled 标记错误（页面将卸载，调用方静默）——调用方不再特判 401。

// auth/guard.ts —— beforeEach：/login 已登录按 next 回跳；护门页无 token 记
// fullPath（含 ?task= query）跳登录。伪码见 0003 §2。
```

登录页表单对接现有 `POST /api/auth/login`（代理 tuanzi-server-base）与 `DEV_LOGIN=1` 时的 `POST /api/auth/dev-token` 直通——后端零改动。

### 4.2 SSE 过继为 composable

```ts
// sse/useEventStream.ts
useEventStream(taskId, { onEvent, onEnd, onError })
// 内部：fetchAuth 起流（EventSource 不能带 Authorization 头，禁用）→
// getReader + TextDecoder 按 \n\n 拆帧 → partial 增量帧与完整帧分流 →
// AbortController 绑 onScopeDispose（组件卸载自动掐流，等价现 sseAbort）→
// 150ms 帧合流（现 scheduleRender 语义）一并过继，防打字机碎片焊死主线程。
```

过程页的「终态判定以服务端 `terminal` 字段/end 帧为唯一真相源」「`ch`/`phase` 是泳道消费字段」两条事件契约原样继承，前端不自带词表。

## 5. FastAPI 伺服改动清单（0005 §1.2 定型）

main.py 最小 diff：

| 删 | 加 |
|---|---|
| 6 个页面壳路由（`/login`、`/`、`/process/{id}`、`/course/new`、`/review/{id}`、`/gate/{id}`） | `SPAStaticFiles` 子类（~15 行：404 回退 index.html，`/api`/`/preview`/`/health` 前缀排除保 JSON 404） |
| `PAGES_DIR` / `STATIC_DIR` 常量、`/static` mount | `WORKBENCH_DIST_DIR` 常量（`workbench/dist`，repo 根下） |
| `service/app/pages/`（6 html）、`service/app/static/auth.js` | `create_app(workbench_dist=...)` 注入参数 + 末尾 `app.mount("/", SPAStaticFiles(..., html=True, check_dir=False))` |

**保留不动**：`/preview/{task_id}/` 直出路由（mount 之前注册天然优先）；`/api/*` 全部端点；「只绑 127.0.0.1:9100」不变量（`__main__.py` 不碰）；Nginx 9200 配置（已是全量反代 + SSE 关缓冲，SPA 资产同路透传）。

**排除逻辑的测试把守**：`/api` 前缀不回退不是洁癖——`test_dev_token_404_without_env` 靠它存活（否则未知 `/api/*` 吃到 index.html 200 HTML，API 语义崩塌）。

## 6. 构建与部署通路（dist 提交进 git）

- 本地（Mac）`npm run build`；dist 随功能 commit 或单独 build commit 提交。
- `.gitignore` 加例外 `!workbench/dist/`（现有 `dist/` 是全局限配）。
- build 脚本把源 commit sha 写进 `dist/build-stamp.json`（对账凭据，仿 VENDOR.md 思路）。
- 部署链**零改动**：CVM `git pull && systemctl restart tuanzii-gen` 即生效；CVM 不装 node；workbench dist 不进 `/var/www/tuanzii` web 根（「web 根只有生成服务一个写入者」不冲突）。
- 退路（b 案 CVM 现场构建）触发条件与迁移动作见 [0005 §3](spa-serving-deploy-path.md)，本方案不启用。

## 7. 本地开发姿势

双终端：终端 1 `cd service && ./dev.sh`（后端 9100）；终端 2 `cd workbench && npm run dev`（vite 5173，`server.proxy` 把 `/api`、`/preview` 代理到 9100）。同源同路径无 CORS；SSE 代理零特殊配置（http-proxy-3 流式透传 + 服务端 `: ping` 心跳叠加）。`dev.sh` 不动。

## 8. big-bang 切换步骤（施工顺序）

1. `workbench/` 脚手架 + theme 三文件灌 token（App 空壳能起）
2. auth 三件套（token/fetch/guard）+ LoginPage 打通真登录
3. ConsoleShell 骨架 + 路由表九条（页面先占位）
4. 页面逐页实现并对照旧壳功能清单验收（顺序建议：Tasks → Courses → Settings → CourseForm → Process → Review → Gate；每页清单见各页旧壳，关键资产：STATUS_META、draft 轮询、SSE 帧合流、ask 面板、批次放行/打回、闸门逐条裁决、提示词保存/恢复）
5. main.py 换 SPAStaticFiles + 删旧壳（§5 表格执行）
6. pytest 改造（§9）全绿
7. `vite build` + `.gitignore` 例外 + build-stamp + 提交 dist
8. 文档同步（§10）
9. 上线 = `git push` → CVM `git pull` → `systemctl restart tuanzii-gen`

**不搞新旧共存双路由表**（0002 #8）——第 5 步之前旧壳照常服役，之后一次切净。

## 9. pytest 更新清单（现状 96 个）

| 用例 | 动作 |
|---|---|
| `test_auth_login.py::test_login_page_public` | **改**：tmp 造 `index.html`（哨兵串）+ assets，`create_app(workbench_dist=tmp)`；断言 `/login`、`/`、`/process/任意` 回 index.html，assets 直出 |
| `test_auth_login.py::test_shared_auth_js_served` | **删**（auth.js 退役） |
| 新增 `test_spa_fallback_excludes_api` | **加**：未知 `/api/*` → 404 且 JSON Content-Type（把守 §5 排除逻辑） |
| 其余 93 个（含新增的 test_agent_settings / test_courses_api，纯 API） | 不动 |

`create_app(store=...)` 旧签名兼容（新参数带默认值）。

## 10. 文档同步清单

- `CLAUDE.md`：架构二页面壳段改写（pages/*.html → workbench/）；文件映射表删 pages/static 行、加 workbench/ 行；「6 个页面壳」表述；测试计数
- `service/README.md`：端点表删 6 个页面壳行；加「workbench SPA」章节（开发两步、构建、dist 提交纪律）
- `CONTEXT.md`：词汇补 workbench/SPA/ConsoleShell 等术语（存在则改）
- 根 `README.md`：不动（门户区不受本重建影响）

## 11. 迷雾区接口（本方案刻意不锁的部分）

- **过程页组件拆分**：ProcessPage 是全站最重页（SSE + 打字机 + 泳道 + 提问面板 + 质检抽屉）。施工时允许拆 `ProcessTimeline` / `LaneBar` / `AskPanel` / `QcPanel` 子组件，组件边界在实现 ticket 里定，本方案只锁 `useEventStream` 的对外签名（§4.2）。
- **闸门/验收页表格化深度**：任务列表已验证分组表格 API（0004 §2）；Review/Gate 页是否上 rowSpan 分组（按批次/按规则类分组）由施工 ticket 按实际数据密度决定，不预先锁形态。
- **课程页与门户联动**（点击章节级跳转、预览嵌入等增强）：YAGNI，上线后按站长真实使用反馈另立案。

---

## 附：签字

- [x] 站长确认本方案（2026-08-24）= `issues/0007` 关闭、`issues/0001` 地图关闭；施工另起旅程（建议 to-spec → to-tickets 拆票：基建 3 票（脚手架/auth/壳）+ 页面 7 票 + 伺服切换 1 票 + 文档 1 票量级）。
