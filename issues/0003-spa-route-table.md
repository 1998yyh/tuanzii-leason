---
id: 3
title: SPA 路由表逐条映射设计
status: closed
labels: [wayfinder:task]
parent: 1
blocked_by: []
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 站长确认）

> 吸收两项 ticket 之后的现状：**四 tab 改造**（home 拆出课程/任务/新建/Agent 设置四个工作区，新增 `/api/courses`、`/api/settings/prompts` 数据端点）与 **[0006 原型](0006-console-layout-prototype.md) 验收**（四菜单信息架构已亲手点过）。原 Question 里的「六页」清单按此更新为九条 SPA 路由。

### 1. 路由表（Vue Router，history 模式）

| 路径 | 组件 | 守卫 | 信息架构 |
|---|---|---|---|
| `/login` | LoginPage | 公开（已登录则按 `next` 回跳） | 壳外独立页，全站唯一登录入口 |
| `/` | CoursesPage | 护门 | 一级导航 📚 课程（默认首页） |
| `/tasks` | TasksPage | 护门 | 一级导航 📋 任务 |
| `/course/new` | CourseFormPage | 护门 | 一级导航 ✚ 新建课程；`?task={id}` 带参编辑保留（任务表格「去锁定」入口） |
| `/settings` | SettingsPage | 护门 | 一级导航 ⚙️ Agent 设置 |
| `/process/:id` | ProcessPage | 护门 | 详情页：不占一级导航，从任务表格进，侧导航高亮归位 `/tasks` |
| `/review/:id` | ReviewPage | 护门 | 同上 |
| `/gate/:id` | GatePage | 护门 | 同上 |
| `/:pathMatch(.*)*` | — | 护门 | 通配未匹配 → 重定向 `/`（KISS，不单设 404 页） |

**路由不认领的前缀**（FastAPI 侧原样处理，SPA 的 history fallback 排除，对齐 [0005](0005-spa-serving-deploy-path.md) 结论）：

- `/api/*` —— JSON API（含新增的 `/api/courses`、`/api/settings/prompts`）
- `/preview/*` —— 课程预览 HTML 直出（详情页「预览课程」一律 `target="_blank"` 新窗口，不进 SPA）
- `/static/*` —— 共享脚本现状保留挂载（auth.js 职责过继 composable 后是否退役，归 0007 旧壳删除清单拍板）
- `/health` —— 探活

### 2. 守卫逻辑伪码（auth.js 语义的等价过继，token key 不变 = `tuanzii_token`）

```ts
// 防开放重定向：只收 / 开头且非 // 的站内路径（// 是协议相对外链）
function safeNext(raw: unknown): string {
  const s = typeof raw === 'string' ? raw : ''
  return s.startsWith('/') && !s.startsWith('//') ? s : '/'
}

router.beforeEach((to) => {
  const token = localStorage.getItem('tuanzii_token')
  if (to.path === '/login') {
    // 已登录再访问登录页：按 next 回跳（缺省/非法回首页）；未登录放行
    return token ? safeNext(to.query.next) : true
  }
  // 护门页无 token：记 fullPath（含 query，?task= 带参编辑不丢）跳登录
  return token ? true : { path: '/login', query: { next: to.fullPath } }
})

// 登录成功：LoginPage 提交换得 token 后
router.replace(safeNext(route.query.next))

// fetch 封装（等价 fetchAuth）：自动带 Bearer；401 清 token 跳登录，调用方不特判
async function fetchAuth(url: string, opts?: RequestInit): Promise<Response> {
  const resp = await fetch(url, withBearer(opts))
  if (resp.status === 401) {
    localStorage.removeItem('tuanzii_token')
    router.push({ path: '/login', query: { next: router.currentRoute.value.fullPath } })
    throw handled(new Error('401：凭证失效，已跳转登录页'))  // handled 标记：页面将卸载，调用方静默
  }
  return resp
}
```

SSE 不过路由守卫：过程页流订阅走 `fetchAuth`（fetch 流 + getReader，绕开 EventSource 不能带 Authorization 头的限制，0002 已定过继为 composable），401 由 fetchAuth 统一跳走。

### 3. 外链行为

- `/preview/{id}/` 课程预览：`target="_blank"` 新窗口，不进 SPA 路由（生产语义原样）
- 课程页「打开课程 →」：`PORTAL_BASE_URL` 拼门户地址（跨端口/跨域），新窗口外链
- 登出：清 token → `/login`（不设 next）

## Question

把现有六条页面壳路由逐条映射成 Vue Router 路由表，产出方案由站长确认：

- 现状清单：`/`（home 任务列表）、`/login`、`/course/new`（含 `?task={id}` 带参编辑）、`/process/{id}`、`/review/{id}`、`/gate/{id}`
- 路由守卫：无 token → `/login?next=<站内路径>`；登录成功按 next 回跳；401 统一拦截（等价 auth.js 现行语义）
- history 模式与 FastAPI fallback 的边界：`/api`、`/preview`、`/static`、`/health` 不属于 SPA——路由表不认领这些前缀
- 新骨架的信息架构：六页在侧导航里的归属（哪些进导航一级入口、哪些是任务流程内的上下文跳转，如 home → process/review/gate 按状态直达）
- 外链行为：`/preview/{id}/` 课程预览维持新窗口打开，不进 SPA 路由

产出：路由表 + 守卫逻辑伪码，作为 resolution 评论记回本 ticket。
