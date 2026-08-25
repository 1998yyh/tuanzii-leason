---
id: 5
title: SPA 伺服与构建部署通路设计
status: closed
labels: [wayfinder:research]
parent: 1
blocked_by: []
assignee: research-agent（2026-08-20 绘图会话放出）
---

## Question

FastAPI 伺服 SPA dist 的最小改法 + 构建部署通路（基线已定向：FastAPI 伺服、Nginx 不动、big-bang 切换）：

1. **伺服挂法**：StaticFiles `html=True` + history fallback 的具体实现（自定义 404 回退 index.html 的路由写法），`/api`、`/preview`、`/static`、`/health` 排除的注册顺序保障；对照 `service/app/main.py` 现状给最小 diff 思路
2. **本地开发姿势**：vite dev server 代理 `127.0.0.1:9100`（含 SSE `/api/tasks/{id}/events/stream` 的代理注意点）vs `vite build --watch`；`dev.sh` 怎么配合
3. **生产构建通路**：repo 在 CVM `/opt/tuanzii-leason` 有 clone、git 是两机对账底座——dist 提交进 git / CVM 装 node 现场构建 / 本地构建后随发布口上传，三者取舍（结合 `service/deploy/bootstrap.sh` 现状与「web 根只有生成服务一个写入者」约束；注意控制台 dist 由 FastAPI 伺服、不走 web 根）
4. **测试影响面**：现有 71 个 pytest 里哪些断言页面壳 HTML，切换时怎么改

发现落 `docs/research/spa-serving-deploy-path.md`，resolution 评论回链该文件。

## Resolution

伺服挂法 = `StaticFiles` 子类覆写 `get_response`（404 回退 index.html，`/api`/`/preview`/`health` 前缀排除保 JSON 404），`create_app` 末尾 `app.mount("/")` 兜底；本地开发用 vite dev server 代理（SSE 零特殊配置）；生产构建推荐 (a) dist 提交进 git（部署链零改动）；测试影响仅 2 个页面壳用例（tests/test_auth_login.py）。详见 [docs/research/spa-serving-deploy-path.md](../docs/research/spa-serving-deploy-path.md)。
