---
id: 7
title: 控制台重建方案定稿
status: closed
labels: [wayfinder:task]
parent: 1
blocked_by: [3, 4, 5, 6]
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 方案定稿，站长签字通过）

定稿方案落 **[docs/workbench-rebuild-plan.md](../docs/workbench-rebuild-plan.md)**，四张前置 ticket 结论全部缝入：

- 脚手架：`service/workbench/`（Vite + Vue3 + TS + Naive UI，无 Pinia），目录树到页面文件级；**命名拍板**——原规划名 console，站长拍板改 `workbench`（对齐「站长工作台」自称，消 devtools console 歧义），历史文档的 console 字样按 workbench 读
- 路由表：九条（0003 成果），一级四菜单 + 详情页归位 + fallback 排除前缀
- token 单源：`tokens.ts` 两路消费（overrides + css-vars），accent 三态显式给齐
- 认证/SSE 过继：auth 三件套 + `useEventStream` composable，auth.js 语义逐条等价
- 伺服：`SPAStaticFiles` 子类 + 末尾 `mount("/")`，`/api`/`/preview`/`/health` 排除有测试把守
- 部署：dist 提交 git（部署链零改动）+ build-stamp 对账；big-bang 九步切换
- pytest：96 个现状，2 改 1 删 1 新增；文档同步四件套
- 迷雾区留口：过程页组件拆分、闸门/验收表格化深度不预锁

站长在方案文档末尾「签字」栏打勾 = 本票与地图 0001 关闭；施工另起旅程（建议 to-spec → to-tickets 拆票）。

## Question

汇总全图结论，定稿《服务区控制台前端重建方案》——这是本地图的终点交付物：

- 吸收四张前置 ticket 的结论：[SPA 路由表逐条映射设计](0003-spa-route-table.md)、[Naive UI 暗黑 token 对接与分组表格能力调研](0004-naive-ui-console-fit.md)、[SPA 伺服与构建部署通路设计](0005-spa-serving-deploy-path.md)、[布局原型：控制台骨架 + 任务列表表格化](0006-console-layout-prototype.md)（站长验收意见）
- 定稿内容清单：脚手架目录位置（service/ 下何处）、路由表、token 单源方案、FastAPI 伺服改动清单、构建部署通路、big-bang 切换步骤、旧壳删除清单、pytest 更新清单、文档同步清单（CLAUDE.md / service/README.md / CONTEXT.md）
- 顺带收尾：[控制台重建基线决策](0002-console-rebuild-baseline.md) 里 SSE 过继、认证过继两条在定稿中落成具体设计段落
- 方案里为迷雾区留接口：过程页组件拆分、闸门/验收页表格化的后续设计入口写清楚

站长签字确认 = 本地图关闭；施工（六页实现 + 切换执行）另起旅程。
