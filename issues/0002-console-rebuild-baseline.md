---
id: 2
title: 控制台重建基线决策
status: closed
labels: [wayfinder:task]
parent: 1
blocked_by: []
assignee: laowang
---

## Question

绘图会话的两轮 grilling（Q1–Q8）需要沉淀为地基：范围、布局取向、终点形态、技术栈、视觉、伺服通路、认证、切换策略——后续所有 ticket 都站在这些答案上。

## Resolution

2026-08-20 站长两轮拍板：

1. **范围**：只重建服务区控制台六页（login / home / process / course-form / review / gate）；门户区不动，零依赖红线保留
2. **布局取向**：骨架（宽屏 + 侧导航 + 顶栏 + 主数据区）与数据密度（表格化替代卡片堆）一起换，参照站长提供的分组表格参考图（类目格纵向合并 + 字母徽章 + 指标列）
3. **终点**：方案定稿 + 可点原型，不含施工
4. **技术栈**：Vue 3 + Vite + TypeScript + Vue Router + Naive UI（单一组件库）；Pinia 等状态库不引（YAGNI，auth 一个 composable 就够）
5. **视觉**：沿用 Guardnet 暗黑 token（纯黑 `#000` + 冰蓝 accent `#8fb1ff`），抽成单一 token 源文件，皮肤不换
6. **伺服**：FastAPI StaticFiles 伺服 SPA 的 dist，history fallback 排除 `/api`、`/preview`、`/static`、`/health`；Nginx 9200 配置不动，「只绑 127.0.0.1」安全不变量原样成立
7. **认证**：token 仍躺 localStorage，SPA 路由守卫 + 封装 fetch 等价过继 auth.js 职责（401 清 token 跳 `/login?next=`，`next` 只收站内路径防开放重定向）；后端零改动。SSE 现状（fetch 流 + getReader 绕开 EventSource 不支持 Authorization 头的限制，见 process.html:167）SPA 原样过继为 composable
8. **切换**：big-bang——六页做齐一次切换，旧壳删干净；不搞新旧共存双路由表。原型只做骨架 + 任务列表（过程页放静态占位）
