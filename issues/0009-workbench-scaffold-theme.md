---
id: 9
title: workbench 脚手架 + Guardnet token 单源
status: closed
labels: [ready-for-agent]
parent: 8
blocked_by: []
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 验收全绿关闭）

- 工程落 **仓库根 `workbench/`**（施工启动时站长改拍：与 `service/` 同级，替代初稿 `service/workbench/`；定稿/spec/ticket 路径引用已全面对账）
- 依赖组合：vite 8 + vue 3.5 + vue-router 4.5 + naive-ui 2.45 + TS 5.9；**vitest 升 4.1.11**——vite 8 是 rolldown 系，vitest 3 内嵌 rollup 系 vite，`vue-tsc` typecheck 时 Plugin 类型两边打架，4.x 已对齐（情报留给后续施工者：别再装 vitest 3）
- theme 三文件（tokens / overrides / css-vars）落地，accent 三态 `#8fb1ff`/`#b7caff`/`#6f93e8` 显式给齐；`tests/theme.spec.ts` 3 条把守（三态完整 / overrides 同源 / css-vars 注入）
- vite proxy `/api`、`/preview` → 9100 实测：直连 401、代理 401，行为一致
- 验证：`npm run test` 3 绿 + `npm run typecheck` 干净 + dev server 首页 200（title「团子课堂 · 站长工作台」）

**Blocked by**：无 —— 可以立即开始（本旅程 frontier）。

## 要构建什么

站长在本地一条命令拉起 workbench 开发服务器，看到一个灌好 Guardnet 暗黑皮肤的空壳应用（纯黑 `#000` 底 + 冰蓝 `#8fb1ff` accent，hover/pressed 三态正确），前端测试运行器就绪可跑；后端代理打通，空壳就能摸到真后端。

## 验收标准

- [ ] `workbench/` 脚手架（仓库根，与 `service/` 同级；Vite + Vue 3 + TS + Vue Router + Naive UI，**无 Pinia**——YAGNI）`npm install` 后 `npm run dev` 可起
- [ ] token 单源一份数据两路消费（Naive 组件走 GlobalThemeOverrides，手写元素走 `:root` CSS 变量），与门户 `portal.css` 同名同值；n-config-provider 接 darkTheme + overrides + zhCN
- [ ] accent 三态 `#8fb1ff` / `#b7caff` / `#6f93e8` 在 token 源显式给齐（派生色坑：hover/pressed 不自动重算），按钮三态反馈正确
- [ ] vitest + happy-dom 接入，`npm run test` 跑空套件全绿（不引 @vue/test-utils）
- [ ] vite dev server proxy 把 `/api`、`/preview` 代理到 127.0.0.1:9100（SSE 流式透传零特殊配置）
- [ ] `dev.sh` 不动；双终端开发姿势可复现（终端 1 `./dev.sh`，终端 2 `npm run dev`）
