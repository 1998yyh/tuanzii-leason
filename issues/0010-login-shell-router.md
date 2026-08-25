---
id: 10
title: 可登录的骨架——auth 三模块 + 登录页 + ConsoleShell + 九条路由
status: closed
labels: [ready-for-agent]
parent: 8
blocked_by: [9]
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 关闭）

- auth 三模块 TDD 落地（token / fetch / guard），vitest **16 条全绿**：safeNext 防开放重定向（含数组 query 拒收）、Bearer 注入与自定义头合并、401 handled 语义、守卫三分支（`?task=` query 不丢）、通配重定向
- **设计一手**：fetch 层不依赖 router——401 跳转做成 handler 注入（main.ts 装配 `makeUnauthorizedHandler`），测试 spy 即可；TDD 抓出时序约定「401 先 clearToken 再调 handler」（否则守卫把 /login 当已登录回跳弹走），已写进 guard.ts 注释
- ConsoleShell C2 骨架（侧导航四菜单 + 顶栏登出 + `meta.menuKey` 高亮归位）；九条路由嵌套装配；登录页对齐旧壳契约（accessToken 字段、dev-token 404 探测藏按钮、radial-glow 背景）
- 实弹验证（vite 5173 代理 → 9100）：dev-token 直通拿真 token ✅、带 token `/api/me` 200 ✅、假 token 401 ✅、SPA 路由 `/` `/login` `/tasks` `/process/abc123` 直开全 200 ✅
- 验证范围如实记录：机器与 API 层全绿；**UI 手感（表单真点、菜单切换、登出）未做浏览器级验证**——dev server 在 5173 跑着，请站长顺手点验，不对劲随时重开本票

**Blocked by**：`issues/0009-workbench-scaffold-theme.md`

## 要构建什么

站长在 dev 里完成完整进出闭环：登录页真登录（或本地 dev-token 直通）→ 按 `next` 回跳 → 进入带侧导航四菜单的宽屏骨架 → 四菜单切换看到占位页 → 详情页路由高亮归位「任务」→ 敲错 URL 回首页 → 任何 401 自动清 token 送回登录 → 一键登出。auth.js 的每一条语义在新工程里有等价物且有人把守。

## 验收标准

- [ ] auth 三模块等价 auth.js 语义：token key 不变 = `tuanzii_token`；fetch 封装自动带 Bearer、401 清 token 跳 `/login?next=<fullPath>` 并抛 handled 标记错误（调用方不特判 401）；`safeNext` 只收 `/` 开头且非 `//` 的站内路径，非法回 `/`
- [ ] 登录页对接现有 `POST /api/auth/login`；DEV_LOGIN=1 时 `POST /api/auth/dev-token` 直通；登录成功按 safeNext(next) 回跳——**后端零改动**
- [ ] 九条路由全登记（路由表见 `issues/0008` 决策 3）：一级四菜单 + 详情三页 + login + 通配重定向 `/`；守卫三分支正确（护门页无 token 记 fullPath 跳登录、登录页已登录按 next 回跳、`?task=` query 不丢）
- [ ] ConsoleShell C2 共享骨架：侧导航四菜单（📚课程 `/`、📋任务 `/tasks`、✚新建 `/course/new`、⚙️设置 `/settings`）+ 顶栏（含登出，清 token 回 `/login` 不带 next）+ 内容区；详情页不占一级导航、高亮归位 `/tasks`
- [ ] vitest：safeNext / fetch 401 handled / 守卫三分支 单测全绿
- [ ] 全站 Guardnet 暗黑皮肤无裸奔区域；token 仍躺 localStorage（ADR-0001 原样过继）
- [ ] 参考 `.scratch/console-proto/` 结构与写法，**代码不直接提升**（原型纪律）
