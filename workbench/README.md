# workbench —— 站长控制台 SPA

「团子课堂」生成服务的站长操作台面：Vue 3 + Vite + TypeScript + naive-ui（无 Pinia）。
2026-08 重建取代旧页面壳。

## 常用命令

```bash
npm run dev        # vite dev（127.0.0.1:5173，代理 /api 与 /preview → 127.0.0.1:9100，后端由 service/dev.sh 起）
npm run build      # 产 dist/ + 烙 dist/build-stamp.json（源 commit sha 对账凭据）——改前端后必跑并提交 dist
npm run test       # vitest 单测（auth 三模块 + useEventStream + theme）
npm run typecheck  # vue-tsc 严格类型检查
```

## 目录结构

```
src/
├── api/        # 各业务域 API 封装（走 auth/fetch）
├── auth/       # 三模块：token（localStorage 读写）/ fetch（封装 + 401 清 token 跳登录）/ guard（路由守卫）
├── sse/        # useEventStream：fetch 流 \n\n 拆帧——禁 EventSource（不能带 Authorization 头）
├── theme/      # tokens.ts：Guardnet token 单源，两路消费（naive overrides + CSS 变量）
├── domain/     # 领域类型与状态展示映射（终态词表以服务端 TERMINAL_STATUSES 为准，前端不自带）
├── pages/      # 八页：Login + 一级四（课程/任务/新建/设置）+ 详情三（过程/验收/闸门）
├── tasks/      # useTaskList：任务读取、重试、回收与恢复的状态/副作用
├── components/ # 共享组件（含 tasks/ 任务表与单行操作）
└── router.ts   # 九条路由 + 通配重定向
```

## 构建与部署纪律（红线）

- **`dist/` 提交进 git**：CVM 不装 node、绝不现场构建，dist 即部署物——改前端不跑 build 提交，等于没改
- **部署链零手动**：CVM `git pull && systemctl restart tuanzii-gen` 即上线
- **生产伺服**：FastAPI 末尾 `SPAStaticFiles` 直出 dist（SPA 路由回退 index.html；`/api`/`/preview`/`/health` 排除保 JSON 404）
- **dist 不进 web 根**：只进服务伺服，与门户 `/var/www/tuanzii` 发布链无关
- **stamp 对账**：`build-stamp.json` 的 `source_commit` 烙的是构建时 HEAD，「先构建后提交」流程下比落地 commit 差一跳（自引用鸡蛋问题）——配 `built_at` 按近似 sha 用

## 关键设计（改动前先读）

- 登录 token 存 localStorage、不代理 refresh——[docs/adr/0001](../docs/adr/0001-login-token-lifecycle.md)
- 服务端验签不比对 sub 是知情决策，别当 bug 修——[docs/adr/0002](../docs/adr/0002-verify-without-sub-comparison.md)
- `next` 回跳只接受 `/` 开头且非 `//` 的站内路径（防开放重定向）
- Guardnet 视觉 token 与门户同名同值——改 token 要同步 `portal.css` 与 `courses/*/assets/course.css`
- 失败任务采用分阶段重试：草案失败新建关联尝试，锁定后失败从 checkpoint 续跑；终态任务可移入七天回收站并恢复
