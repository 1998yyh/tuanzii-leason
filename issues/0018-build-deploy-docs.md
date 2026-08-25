---
id: 18
title: 构建部署通路 + 文档同步——dist 提交 git 与三件套改写
status: closed
labels: [ready-for-agent]
parent: 8
blocked_by: [17]
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 关闭）

- `.gitignore` 例外落地：`!workbench/dist/`（`git check-ignore` 实证 dist 可见、node_modules 仍压住）；`npm run build` 串联 `scripts/build-stamp.mjs`——源 commit sha + 构建时间烙进 `dist/build-stamp.json`（仿 VENDOR.md 对账凭据思路）
- 文档三件套同步：CLAUDE.md v2.1（身份定义加工作台区、命令块、文件映射表删 pages/static 加 workbench+SPAStaticFiles、双 seam 测试要求、dist 提交纪律、pytest 计数 71→96）；service/README.md（端点表 6 壳行合一 SPA 伺服行 + workbench SPA 章节：本地两步/构建/dist 纪律）；CONTEXT.md（页面壳标注退役、控制台改写、补 workbench/SPA 伺服回退/ConsoleShell 三术语）
- 根 README.md 未动（门户区不受影响）；dist 不进 web 根（README 写明边界）
- dist 提交动作留收尾阶段随全量提交一并请示站长（git 纪律）

**Blocked by**：`issues/0017-spa-serving-cutover.md`

## 要构建什么

站长本地构建 workbench dist 提交进 git（带 build-stamp 对账凭据），文档三件套同步到新架构真相——此后部署链零改动：CVM `git pull && systemctl restart tuanzii-gen` 即上线，CVM 不装 node。（上线动作本身站长手动执行、另行请示，不在本票。）

## 验收标准

- [ ] `npm run build` 产 dist；`.gitignore` 加例外 `!workbench/dist/`（现有 `dist/` 是全局限配）
- [ ] build 脚本把源 commit sha 写进 `dist/build-stamp.json`（对账凭据，仿 VENDOR.md 思路）
- [ ] dist 提交进 git（提交逐次请示站长——CLAUDE.md git 纪律）
- [ ] `CLAUDE.md`：架构二页面壳段改写（pages/*.html → workbench/）、文件映射表删 pages/static 行加 workbench 行、测试要求补 vitest 行（双 seam）、「6 个页面壳」表述、测试计数
- [ ] `service/README.md`：端点表删 6 个页面壳行；加「workbench SPA」章节（本地开发两步、构建、dist 提交纪律）
- [ ] `CONTEXT.md`：补 workbench / SPA / ConsoleShell 术语，控制台定义改写
- [ ] 根 `README.md` 不动（门户区不受本重建影响）
- [ ] workbench dist 不进 `/var/www/tuanzii` web 根（「web 根只有生成服务一个写入者」不冲突）；b 案（CVM 现场构建）不启用
