---
id: 1
title: 服务区控制台前端重建——方案与原型
status: closed
labels: [wayfinder:map]
---

## Destination

一份敲定的「服务区控制台」前端重建方案（技术栈 / 路由 / 布局骨架 / 伺服与部署通路 / 切换策略全部定死），外加一个可点的布局原型（骨架 + 任务列表）经站长亲手验收。本图不含施工——六页实现与切换执行是方案定稿之后的另一段旅程。

**✅ 地图关闭（2026-08-24）**：定稿方案 [docs/workbench-rebuild-plan.md](../docs/workbench-rebuild-plan.md) 站长签字通过（原名 console，定稿拍板 `service/workbench/`）；原型 `.scratch/console-proto/` 验收通过。施工另起旅程。

## Notes

- 领域：团子课堂服务区（`service/`）——创作者侧控制台前端重建；门户区不碰（零依赖红线保留）
- 每个会话先读：`CLAUDE.md`（服务区规范 + 安全不变量）、`CONTEXT.md`（词汇表），再读本图
- 技能约定：prototype ticket 走 `tuanzii:prototype`；research ticket 走 `tuanzii:research`；对话类 ticket 走 `tuanzii:grilling` + `tuanzii:domain-modeling`
- tracker 约定：本地 markdown tracker，`issues/` 目录一 issue 一文件；frontmatter 记 `labels`/`status`/`parent`/`blocked_by`/`assignee`；**认领 = 动手前先把 assignee 写成自己**
- git 纪律：提交/分支/推送需站长明确点头（CLAUDE.md ❌）——research 产物直接落 `docs/research/` 工作树，**不开 research/<name> 分支**（对 wayfinder 默认流程的有意偏离，CLAUDE.md 优先）

## Decisions so far

<!-- 索引——一行摘要 + 链接，细节去 ticket 里看 -->

- [控制台重建基线决策](0002-console-rebuild-baseline.md) —— 范围锁服务区六页；Vue3+Vite+TS+Naive UI；暗黑 token 抽单源；FastAPI 伺服 dist；JWT 原样过继；big-bang 切换；原型只做骨架+任务列表
- [SPA 路由表逐条映射设计](0003-spa-route-table.md) —— 九条路由定案：一级四菜单（课程/任务/新建/Agent 设置）+ 详情页归位 + login + 通配重定向；守卫与 fetchAuth 等价过继 auth.js 语义
- [SPA 伺服与构建部署通路设计](0005-spa-serving-deploy-path.md) —— StaticFiles 子类覆写 get_response 做 history 回退、`app.mount("/")` 兜底且四条前缀天然优先；本地 vite dev 代理（SSE 零特殊配置）；生产走 dist 提交进 git；测试仅 2 个页面壳用例受影响
- [Naive UI 暗黑 token 对接与分组表格能力调研](0004-naive-ui-console-fit.md) —— 够用，不换库：rowSpan/render 官方 API 直给分组表格；Guardnet token 经 GlobalThemeOverrides 灌成单一源（hover/pressed 派生色需显式给齐三态）；gzip 约 194 KB 零 CSS 产物
- [布局原型：控制台骨架 + 任务列表表格化](0006-console-layout-prototype.md) —— C2 骨架 + 四菜单站长验收通过；资产 `.scratch/console-proto/`（即弃，仅参考）
- [控制台重建方案定稿](0007-console-rebuild-plan-final.md) —— 终点交付：[docs/workbench-rebuild-plan.md](../docs/workbench-rebuild-plan.md) 签字生效；命名拍板 `service/workbench/`

## Not yet specified

<!-- 战争迷雾：在范围内但还写不成 ticket 的朦胧地带，frontier 推进时毕业 -->

- 过程页（431 行，SSE 泳道 + 提问应答）在新框架里的组件拆分设计——等布局原型验收后才有形状
- 闸门页披露清单、验收页批次列表的表格化细节——同样等原型把骨架定下来
- 施工阶段的任务拆分与验收标准——本图终点是方案，施工另起一段旅程

## Out of scope

<!-- 被有意识地排除在本次任务之外的工作；永不毕业 -->

- 门户区（访客侧）：零依赖红线不动——2026-08-20 基线决策拍板，见 [控制台重建基线决策](0002-console-rebuild-baseline.md)
- 控制台六页的实际施工与切换执行：方案定稿后另起旅程
- 后端 API 改动：基线方向为零改动——SSE 认证现状已查明（fetch 流绕开 EventSource header 限制，process.html:167），SPA 原样过继无新坑；若后续调研逼出后端小改动，回本图重议而非直接施工
