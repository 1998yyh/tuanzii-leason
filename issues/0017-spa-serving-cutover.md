---
id: 17
title: 伺服切换——SPAStaticFiles 扶正 + 旧壳删净 + pytest 改造（big-bang 点）
status: closed
labels: [ready-for-agent]
parent: 8
blocked_by: [11, 12, 13, 14, 15, 16]
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 关闭）

- SPAStaticFiles 落地：404 回退 index.html；`/api`/`/preview`/`/health` 前缀排除保 JSON 404；`create_app(workbench_dist=...)` 注入（默认 REPO_ROOT/workbench/dist，测试注 tmp）；末尾 `mount("/", html=True, check_dir=False)`——dist 缺失启动不炸、请求裸 404
- **排雷情报**：starlette 1.6 `get_path` 会把传入 path 剥前导斜杠（normpath 加工），拿它做前缀匹配必翻车——排除判断走 `scope["path"]` 原始请求路径，与版本加工无关
- 删净：6 页面壳路由、PAGES_DIR/STATIC_DIR、`/static` mount、`app/pages/`（6 HTML）、`app/static/auth.js`——rg 全仓无残留引用
- pytest 改造：1 改（test_login_page_public → tmp 哨兵 index.html + assets 直出断言）1 删（test_shared_auth_js_served）1 新增（test_spa_fallback_excludes_api 断言 JSON 404）——96/96 全绿（删加打平）
- 真机冒烟（真 dist + 重启本地 9100）：`/login`、`/`、`/process/x`、`/gate/x` 回 SPA；assets 直出 text/javascript；`/api/nope`、`/preview/nope/x` 保 JSON 404；`/health` ok
- workbench vitest 24/24 绿（双 seam 闭环）；六页行为一致性留站长抽查

**Blocked by**：`issues/0011` ~ `issues/0016`（全部页面票——big-bang 纪律：六页做齐一次切净，不搞新旧共存双路由表）

## 要构建什么

站长访问 127.0.0.1:9100 直接看到 workbench SPA（不再经 vite dev），刷新任意 SPA 路由不 404，未知 `/api` 路径仍回 JSON 404 而非 index.html；旧页面壳与共享 auth.js 从代码库删干净，全套 pytest 改造后全绿。切换后 Nginx 9200 访客侧语义不变。

## 验收标准

- [ ] SPAStaticFiles 子类：404 回退 index.html；`/api`、`/preview`、`/health` 前缀排除保 JSON 404；`create_app(workbench_dist=...)` 注入（旧签名兼容、新参数带默认值）；末尾 `app.mount("/", SPAStaticFiles(..., html=True, check_dir=False))`
- [ ] 删除：6 个页面壳路由、`PAGES_DIR`/`STATIC_DIR` 常量、`/static` mount、`service/app/pages/`（6 个 HTML）、`service/app/static/auth.js`——删干净不留灰
- [ ] 保留不动：`/preview/{task_id}/` 直出（mount 之前注册天然优先）、全部 `/api/*`、「只绑 127.0.0.1:9100」不变量（`__main__.py` 不碰）、Nginx 9200 配置
- [ ] pytest 改造（现状 96 个）：`test_login_page_public` 改（tmp 造 index.html 哨兵串 + assets，`create_app(workbench_dist=tmp)`；断言 `/login`、`/`、`/process/任意` 回 index.html、assets 直出）；`test_shared_auth_js_served` 删；新增 `test_spa_fallback_excludes_api`（未知 `/api/*` → 404 且 JSON Content-Type）；其余 93 个不动；改造后全绿
- [ ] 切换后六页行为与 vite dev 期验收一致（站长抽查）
- [ ] workbench `npm run test` 全绿（双 seam 闭环：pytest + vitest）
