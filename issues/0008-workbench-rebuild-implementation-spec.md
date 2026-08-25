---
id: 8
title: 控制台（workbench）重建施工 spec——Vue SPA 落地与 big-bang 切换
status: closed
labels: [ready-for-agent]
---

## Resolution（2026-08-24 施工旅程关闭）

子票 0009–0018 十张同日全部验收关闭，spec 落地完毕：

- 基建：脚手架 + Guardnet token 单源（0009）、auth 三模块 + 登录页 + ConsoleShell + 九路由（0010）
- 六页：任务表格（0011）、课程/设置（0012）、开课表单（0013）、过程页 SSE 泳道（0014）、验收（0015）、闸门（0016）
- big-bang 切换（0017）：SPAStaticFiles 扶正、旧六页面壳 + auth.js 删净；pytest 96/96 绿（1 改 1 删 1 新增打平）、vitest 24/24 绿——双 seam 闭环
- 构建部署通路（0018）：`!workbench/dist/` 例外 + build-stamp 对账凭据；文档三件套同步（CLAUDE.md v2.1 / service/README.md / CONTEXT.md）

> 施工入口 spec（已关闭，留档）。权威细节以站长签字定稿 **[docs/workbench-rebuild-plan.md](../docs/workbench-rebuild-plan.md)** 为准（地图 `issues/0001`、定稿 `issues/0007` 均已关闭）；本 spec 与定稿冲突时以定稿为准。历史文档中的 console 字样一律按 workbench 读（2026-08-24 命名拍板）。

## 问题陈述

站长在控制台干活，天天被旧壳绊脚：

- **窄**：六页全是 860px 居中窄列的零框架原生 HTML，任务列表是卡片堆——任务一多，一屏扫不完，关键指标（状态、章进度、更新时间）埋进卡片里找不着。
- **散**：每页各带一套内联 DOM 脚本，同一交互（状态徽章渲染、401 处理、轮询）复制式维护，改一处要同步好几个文件，漏一个就是线上行为不一致。
- **旧**：首页经四 tab 改造已演进为「课程/任务/新建/Agent 设置」四工作区，但壳的信息架构与承载力没跟上；过程页（SSE 泳道 + 打字机 + 提问面板）431 行单文件，再想加功能无从下手。

站长要的是一个宽屏、高密度、单一代码线的操作台面，而不是六份各自为政的 HTML。

## 解决方案

把控制台六页重建为 Vue 3 单页应用（`workbench/` 工程，仓库根与 `service/` 同级：Vite + TypeScript + Vue Router + Naive UI，无 Pinia），一次 big-bang 切净：

- **骨架**：站长验收通过的 C2 形态——左侧页面导航（📚课程 / 📋任务 / ✚新建 / ⚙️设置 四菜单）+ 顶栏 + 内容区；过程/验收/闸门为详情页，不占一级导航。
- **皮肤**：Guardnet 暗黑 token 抽成单一真相源，与门户同名同值，两路消费（Naive 组件走 theme overrides，手写元素走 CSS 变量），皮肤零漂移。
- **鉴权与 SSE**：auth.js 语义逐条等价过继为三个模块（token 读写 / fetch 封装 / 路由守卫）+ 一个 SSE composable，token key 不变、后端零改动。
- **伺服**：FastAPI 侧以 SPAStaticFiles 子类做 history fallback（`/api`/`/preview`/`/health` 前缀排除），末尾 mount 伺服 workbench dist；旧页面壳与共享 auth.js 删干净。
- **部署**：dist 提交进 git（带 build-stamp 对账），部署链零改动——CVM `git pull && systemctl restart tuanzii-gen` 即生效，CVM 不装 node。

## 用户故事

登录与鉴权：

1. 作为站长，我想在登录页提交账号密码（走现有 `POST /api/auth/login` 代理），以便换取 access token 进入控制台
2. 作为站长，我想本地开发 DEV_LOGIN=1 时能用 dev-token 直通登录，以便不起 server-base 也能干活
3. 作为站长，我想登录成功后按 `next` 参数回跳到我原本要去的页面（含 `?task=` query 不丢），以便工作流不被打断
4. 作为站长，我想未登录访问任何护门页时被送往 `/login?next=<当前完整路径>`，以便登录后回来接着干
5. 作为站长，我想已登录时再访问登录页被直接送回站内（按 next 或回首页），以便不看多余表单
6. 作为站长，我想 `next` 只接受 `/` 开头且非 `//` 的站内路径，以便不被钓鱼链接弹去外站（防开放重定向）
7. 作为站长，我想任何请求吃到 401 时自动清 token 跳登录、且调用方不用逐个特判，以便失效凭证自己收拾干净
8. 作为站长，我想一键登出（清 token 回登录页、不带 next），以便收工或换号
9. 作为站长，我想 token 依旧躺 localStorage（ADR-0001），以便 SSE 与 fetch 沿用同一凭证、不引 cookie/CSRF 复杂度

骨架与导航：

10. 作为站长，我想控制台是宽屏骨架（左侧导航 + 顶栏 + 内容区），以便摆脱 860px 窄列、一屏看到更多数据
11. 作为站长，我想一级导航固定四菜单（📚课程 `/`、📋任务 `/tasks`、✚新建 `/course/new`、⚙️设置 `/settings`），以便任何页面一键切换工作区
12. 作为站长，我想进入过程/验收/闸门详情页时侧导航高亮归位「任务」，以便知道自己在哪条业务线里
13. 作为站长，我想未匹配的 SPA 路径重定向回首页，以便敲错 URL 不见白屏（KISS，不单设 404 页）
14. 作为站长，我想「预览课程」「打开课程」一律新窗口外链（`/preview/{id}/` 与门户地址，不进 SPA 路由），以便生产语义原样保留

课程工作区：

15. 作为站长，我想课程页列出门户已上线课程（数据来自 `GET /api/courses`，手风琴卡片），以便掌握线上有哪些课
16. 作为站长，我想展开课程卡片看到简介与跳转链接，以便快速核对访客视角

任务工作区：

17. 作为站长，我想任务列表是高密度表格（替代卡片堆），以便一屏扫完全部任务
18. 作为站长，我想按状态 Tab 过滤 + 关键词搜索任务，以便快速定位目标任务
19. 作为站长，我想任务行的状态徽章与跳转语义沿用 STATUS_META，以便与旧认知完全一致
20. 作为站长，我想按任务状态从操作列直达对应详情页（生成中→过程页、待验收→验收页、待闸门→闸门页），以便少点一步
21. 作为站长，我想草案任务从「去锁定」入口回新建页带参编辑（`?task={id}`），以便接着改草案
22. 作为站长，我想草案会话活跃时列表自动轮询刷新（draft 轮询语义保留），以便看到最新草案状态

新建工作区：

23. 作为站长，我想填开课表单发起草案会话收敛 MISSION/SPEC，以便把开课意图说清
24. 作为站长，我想草案产出后在线编辑 MISSION/SPEC，以便改到满意再锁
25. 作为站长，我想锁定前二选一 gate_mode（auto 锁定即点火 / batch 逐批验收），以便控制生成节奏
26. 作为站长，我想锁定后跳到过程页，以便马上盯生产线

设置工作区：

27. 作为站长，我想设置页看到各 Agent 提示词的生效状态（默认 / 已覆盖）与内容，以便知道生产线在用什么脑子
28. 作为站长，我想编辑并保存提示词覆盖，以便调整生产线行为
29. 作为站长，我想一键恢复默认，以便翻车有退路

过程页：

30. 作为站长，我想过程页实时订阅任务事件流（SSE），以便盯生产线每一拍
31. 作为站长，我想事件按六阶段泳道组织、消费 `ch`/`phase` 字段，以便看清进度结构
32. 作为站长，我想长文本事件有打字机效果且不卡主线程（150ms 帧合流语义过继），以便看得舒服
33. 作为站长，我想 Agent 提问时弹出提问面板并能作答，以便批次不卡死
34. 作为站长，我想任务终态以服务端 `terminal` 字段 / end 帧为唯一真相源（前端不自带词表），以便前后端状态永不打架
35. 作为站长，我想离开过程页时流自动掐断（等价现 sseAbort），以便不挂泄漏连接
36. 作为站长，我想崩溃/刷新后重进过程页能继续看流，以便不丢现场

验收页：

37. 作为站长，我想验收页看到批次列表（每批章范围、状态、已跑轮次），以便决定放不放行
38. 作为站长，我想放行批次一键续跑，以便生产继续
39. 作为站长，我想打回批次必须留评语（进 NOTES.md 供返工），以便打回有依据

闸门页：

40. 作为站长，我想闸门页看到披露扫描发现清单（硬规则 + agent 复核），以便逐条裁决
41. 作为站长，我想每条发现可 fix / remove / waive 三选一，以便精准处理
42. 作为站长，我想选 waive 时强制留证（豁免理由），以便审计有痕
43. 作为站长，我想全部裁决完放行按钮才解锁，以便不漏项
44. 作为站长，我想闸门通过后触发发布上架，以便课程到门户访客可见

视觉：

45. 作为站长，我想控制台全程 Guardnet 暗黑皮肤（纯黑 `#000` 底 + 冰蓝 `#8fb1ff` accent），以便与门户同一气质
46. 作为站长，我想 accent 三态（默认 / hover / pressed）全部正确，以便按钮反馈不翻车

工程与部署：

47. 作为站长，我想本地双终端开发（`./dev.sh` 起后端 + vite dev 代理 `/api`、`/preview` 到 9100），以便改前端秒刷、SSE 照跑、无 CORS
48. 作为站长，我想 dist 提交进 git 并带 build-stamp（源 commit sha 对账凭据），以便 CVM `git pull && systemctl restart tuanzii-gen` 即上线、CVM 不装 node
49. 作为站长，我想 big-bang 一次切净（切换前旧壳照常服役，切换后旧壳删干净），以便不留两套鬼东西维护
50. 作为站长，我想切换后 `/api`、`/preview`、`/health` 语义不变（未知 API 路径仍回 JSON 404 而非 index.html），以便 API 消费方无感

## 实现决策

已定稿（源自 0002–0007 各 ticket resolution，此处为施工浓缩）：

1. **工程定点**：`workbench/`（仓库根，与 `service/` 同级；Vite + Vue 3 + TS + Vue Router + Naive UI，无 Pinia——YAGNI）。命名已拍板 workbench，消 devtools console 歧义；位置 2026-08-24 施工启动时再拍板同级（初稿曾定 `service/workbench/`）。
2. **目录骨架**：`src/` 下分 `theme/`（token 单源）· `auth/`（鉴权三模块）· `sse/`（流 composable）· `api/`（各域 API 薄封装、纯调用无状态）· `components/`（共享骨架）· `pages/`（七页：登录 + 四工作区 + 三详情页中除过程/验收/闸门外的归位——共 Login/Courses/Tasks/CourseForm/Settings/Process/Review/Gate 八个页面组件）。
3. **路由表九条**（Vue Router history 模式，来自 0003 resolution，站长已确认）：

   | 路径 | 组件 | 守卫 | 信息架构 |
   |---|---|---|---|
   | `/login` | LoginPage | 公开（已登录按 next 回跳） | 壳外独立，全站唯一登录入口 |
   | `/` | CoursesPage | 护门 | 一级 📚 课程（默认首页） |
   | `/tasks` | TasksPage | 护门 | 一级 📋 任务 |
   | `/course/new` | CourseFormPage | 护门 | 一级 ✚ 新建；`?task={id}` 带参编辑保留 |
   | `/settings` | SettingsPage | 护门 | 一级 ⚙️ Agent 设置 |
   | `/process/:id` | ProcessPage | 护门 | 详情页，侧导航高亮归位 `/tasks` |
   | `/review/:id` | ReviewPage | 护门 | 同上 |
   | `/gate/:id` | GatePage | 护门 | 同上 |
   | `/:pathMatch(.*)*` | — | 护门 | 通配 → 重定向 `/` |

   SPA 不认领前缀：`/api` / `/preview` / `/static` / `/health`（伺服层排除，见决策 8）。
4. **token 单源**：一份 token 数据两路消费——Naive 组件经 GlobalThemeOverrides 灌入，手写元素（徽章、radial-glow 背景）经 `:root` CSS 变量；与门户 `portal.css` 同名同值。**派生色坑必须遵守**：`primaryColor` 的 hover/pressed 不自动重算，三态（`#8fb1ff` / `#b7caff` / `#6f93e8`）在 token 源显式给齐。组件内读回 naive 变量用官方 `useThemeVars()`。
5. **鉴权三模块等价 auth.js**（token key 不变 = `tuanzii_token`）：token 读写；fetch 封装自动带 Bearer、401 清 token 跳 `/login?next=<fullPath>` 并抛 handled 标记错误（调用方静默、不特判 401）；路由守卫 beforeEach 实现决策 3 表中的守卫列。`safeNext` 只收 `/` 开头且非 `//` 的站内路径，非法回 `/`。登录对接现有 `POST /api/auth/login` 与 DEV_LOGIN=1 时的 `POST /api/auth/dev-token`——**后端零改动**。
6. **SSE 过继为 composable**（对外签名本 spec 锁定，过程页内部拆分不锁）：`useEventStream(taskId, { onEvent, onEnd, onError })`。内部：fetchAuth 起流（EventSource 不能带 Authorization 头，**禁用**）→ getReader + TextDecoder 按 `\n\n` 拆帧 → partial 增量帧与完整帧分流 → AbortController 绑 `onScopeDispose`（组件卸载自动掐流，等价现 sseAbort）→ 150ms 帧合流（现 scheduleRender 语义）防打字机碎片焊死主线程。事件契约原样继承：「终态以服务端 terminal 字段 / end 帧为唯一真相源」「`ch`/`phase` 是泳道消费字段」，前端不自带词表。
7. **共享骨架**：ConsoleShell（C2 形态：侧导航四菜单 + 顶栏 + 内容区）作为四工作区与详情页的统一外壳；详情页高亮归位逻辑在路由层解决。
8. **FastAPI 伺服改动**（main.py 最小 diff）：删 6 个页面壳路由、`PAGES_DIR`/`STATIC_DIR` 常量与 `/static` mount；加 `SPAStaticFiles` 子类（404 回退 index.html；`/api`/`/preview`/`health` 前缀排除保 JSON 404）、`WORKBENCH_DIST_DIR` 常量、`create_app(workbench_dist=...)` 注入参数（旧签名兼容、新参数带默认值），末尾 `app.mount("/", SPAStaticFiles(..., html=True, check_dir=False))`。**保留不动**：`/preview/{task_id}/` 直出（mount 之前注册天然优先）、全部 `/api/*`、「只绑 127.0.0.1:9100」不变量（`__main__.py` 不碰）、Nginx 9200 配置。
9. **构建与部署**：本地 `npm run build`；dist 提交进 git（`.gitignore` 加例外 `!workbench/dist/`）；build 脚本把源 commit sha 写进 `dist/build-stamp.json`（对账凭据，仿 VENDOR.md 思路）；部署链零改动，CVM 不装 node；workbench dist 不进 `/var/www/tuanzii` web 根（与「web 根只有生成服务一个写入者」不冲突）。b 案（CVM 现场构建）为退路，本 spec 不启用。
10. **big-bang 切换九步**（施工顺序，来自定稿 §8）：脚手架+theme → auth 三模块+登录页打通真登录 → 骨架+九条路由（页面先占位） → 页面逐页实现并对照旧壳功能清单验收（顺序 Tasks → Courses → Settings → CourseForm → Process → Review → Gate） → main.py 换 SPAStaticFiles + 删旧壳 → pytest 改造全绿 → vite build + gitignore 例外 + build-stamp + 提交 dist → 文档同步 → 上线（git push → CVM git pull → restart）。**不搞新旧共存双路由表**。
11. **后端零新增端点**：`/api/courses`、`/api/settings/prompts` 已上线，SPA 直接复用；本 spec 全程不动任何 `/api/*` 契约。
12. **ADR 遵守**：token 存 localStorage、不代理 refresh（ADR-0001）原样过继；「验签通过即授权、不比对 sub」（ADR-0002）是知情决策——**施工中不得顺手修掉**，收敛另案。
13. **原型纪律**：`.scratch/console-proto/` 仅作结构与写法参考，**代码不直接提升**——页面逐页正经重写。
14. **迷雾区留口（本 spec 刻意不锁）**：过程页允许拆 `ProcessTimeline`/`LaneBar`/`AskPanel`/`QcPanel` 子组件，边界在实现 ticket 定（本 spec 只锁 `useEventStream` 对外签名）；Review/Gate 页是否上 rowSpan 分组表格由施工 ticket 按实际数据密度决定。
15. **vitest 工程接入**：测试运行器随脚手架一并装（vitest + happy-dom 环境），`npm run test` 跑全量；只测抽离出的纯逻辑单元，不引 `@vue/test-utils`、不做组件渲染/快照测试（YAGNI）。

## 测试决策

站长 2026-08-24 拍板：**双 seam**——守住现有 pytest TestClient HTTP seam，新增 vitest 前端 seam（纯逻辑单元层）。

- **好测试的定义**：只测外部行为（输入 → 输出、可观察副作用：HTTP 请求/响应、localStorage 读写、路由跳转、回调序列），不测实现细节；不 mock 自己拥有的模块之外的任何东西。
- **Seam 一：pytest TestClient HTTP 层**（现状 96 个，唯一既有 seam，继续把守伺服行为与 API 零回归）：
  - `test_auth_login.py::test_login_page_public` **改**：tmp 造 `index.html`（哨兵串）+ assets，`create_app(workbench_dist=tmp)`；断言 `/login`、`/`、`/process/任意` 回 index.html，assets 直出。
  - `test_auth_login.py::test_shared_auth_js_served` **删**（auth.js 退役）。
  - 新增 `test_spa_fallback_excludes_api`：未知 `/api/*` → 404 且 JSON Content-Type（把守 SPA fallback 的 `/api` 排除逻辑——`test_dev_token_404_without_env` 靠它存活）。
  - 其余 93 个（含 test_agent_settings / test_courses_api，纯 API）**不动**——天然回归网把守「后端零改动」基线。
  - 先行参考：`service/tests/test_auth_login.py` 现有用例形态（TestClient fixture + tmp 目录，不碰真生产）。
- **Seam 二：vitest 前端单元层**（新建，本 spec 新增）：
  - 测什么——三个可抽离的纯逻辑单元：`auth/token`（读写 + safeNext 防开放重定向）、`auth/fetch`（Bearer 注入；401 → 清 token + 跳登录 + handled 标记）、`auth/guard`（beforeEach 三分支：登录页已登录回跳 / 护门页无 token 记 fullPath / 放行）、`sse/useEventStream`（`\n\n` 拆帧、partial 增量帧与完整帧分流、终态 onEnd、卸载掐流、150ms 帧合流）。
  - 怎么测——vitest + happy-dom（localStorage / fetch 可 mock）；SSE 用 mock fetch 返回手工构造的 ReadableStream 喂帧，断言 onEvent/onEnd/onError 回调序列。
  - 不测什么——页面组件渲染与快照、Naive UI 库自身行为（信库不测库）；页面级行为验收 = 对照旧壳功能清单逐页人工核对（关键资产清单：STATUS_META、draft 轮询、SSE 帧合流、ask 面板、批次放行/打回、闸门逐条裁决、提示词保存/恢复）。
  - 先行参考：仓库无既有前端测试，形态参照 `service/vendor/validate-course.test.mjs` 的「裸断言 + 单文件可跑」精神（不引测试框架全家桶）。
- **验证闭环**：`cd service && .venv/bin/python -m pytest tests/ -q` 全绿 + `cd workbench && npm run test` 全绿，双绿才收工（CLAUDE.md 测试要求段随文档同步补 vitest 行）。

## 范围之外

- **门户区**：零依赖红线不动（0002 基线拍板），门户代码、构建、发布通路一概不碰。
- **后端 API 新增/改动**：零新增端点；若施工逼出后端改动，回定稿方案重议而非直接施工（0001 地图纪律）。
- **课程页与门户联动增强**（章节级跳转、预览嵌入等）：YAGNI，上线后按站长真实使用反馈另立案。
- **过程页组件拆分的具体边界、Review/Gate 表格化深度**：迷雾区，实现 ticket 里定（决策 14）。
- **E2E / 浏览器级测试体系**：本 spec 不建；如后续需要，仓库另有 e2e 技能链，独立旅程另立。
- **「验签不比对 sub」风险收敛**（ADR-0002 候选 `CHIEF_SUB` 白名单）：另案，本 spec 明确不动。
- **CVM 现场构建（b 案）**：仅作退路记录在案，不启用。
- **「只绑 127.0.0.1:9100」不变量、Nginx 9200 配置、安全组**：一律不碰。

## 补充说明

- **拆票建议**（0007 签字栏口径）：本 spec 施工建议由 to-tickets 接力拆成——基建 3 票（脚手架+theme / auth 三模块 / 骨架+路由）+ 页面 7 票（登录 + 四工作区 + 三详情页中逐页一票，过程页可再拆）+ 伺服切换 1 票（含 pytest 改造）+ 构建部署与文档 1 票。
- **文档同步清单**（施工收尾必做）：`CLAUDE.md`（架构二页面壳段改写、文件映射表换 workbench 行、测试要求补 vitest、「6 个页面壳」表述）、`service/README.md`（端点表删 6 壳行 + 加 workbench SPA 章节）、`CONTEXT.md`（补 workbench / SPA / ConsoleShell 术语、控制台定义改写）；根 `README.md` 不动。
- **git 纪律**：提交/分支/推送需站长明确点头（CLAUDE.md ⚠️）；dist 的 build commit 属施工一部分，同样逐次请示。
- **旧壳删除清单**（切换步执行）：`service/app/pages/`（6 个 HTML）、`service/app/static/auth.js`、`/static` mount——删干净，不留灰。
