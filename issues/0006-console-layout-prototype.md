---
id: 6
title: 布局原型：控制台骨架 + 任务列表表格化
status: closed
labels: [wayfinder:prototype]
parent: 1
blocked_by: []
assignee: laowang（2026-08-20 认领）
---

## Resolution（2026-08-24 站长验收通过）

- **C2 骨架验收**：左侧页面导航纵向 Tab + 顶栏 + 内容区，站长亲手点过确认手感
- **一级四菜单定案**（2026-08-24 吸收生产四 tab 改造后追加验证）：📚 课程 `/` · 📋 任务 `/tasks` · ✚ 新建课程 `/course/new` · ⚙️ Agent 设置 `/settings`；过程/验收/闸门不占一级导航，从任务表格「操作」列进、高亮归位「任务」
- **资产**：`.scratch/console-proto/`（Vue3 + Vite + TS + Naive UI；`bash .scratch/console-proto/start.sh` 一键起；A/B 变体在 `/lab` 回看）
- **纪律重申**：原型即弃——施工时正经重写，不把本目录代码直接提升进生产
- 新增页（课程、Agent 设置）mock 语义照抄生产 `GET /api/courses`、`GET /api/settings/prompts`，为 0003 路由表与 0007 定稿提供了已验证的信息架构

## Question

「宽屏侧导航骨架 + 高密度表格」的手感到底行不行——做一个可点的粗原型让站长亲手验收：

- **骨架**：左侧导航 + 顶栏 + 主数据区，打破解居中的 860px 窄列；Guardnet 暗黑 token
- **任务列表页**：表格化 + 分组 + 密度，参照站长提供的分组表格参考图（类目格合并、徽章、指标列的劲儿）；状态徽章与跳转链接语义沿用现有 STATUS_META
- **过程页**：静态占位即可（不做真 SSE，泳道摆个样子）
- **路由跳转手感可点**：至少 home ↔ login ↔ process 占位之间能来回跳

走 `tuanzii:prototype` skill；用 Vue3 + Vite + TS + Naive UI 脚手架直接搭（顺便验证框架手感，原型即弃）。若 [Naive UI 暗黑 token 对接与分组表格能力调研](0004-naive-ui-console-fit.md) 结论已出则吸收之；未出则**不等**——原型验证的是布局不是组件库，组件库被否了骨架照样成立。

原型作为资产链接挂回本 ticket（不入 dist、不进发布通路）。
