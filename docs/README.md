# docs/ —— 设计文档区

## 生效中（改动代码前先读）

| 文档 | 决策 |
|---|---|
| [adr/0001-login-token-lifecycle.md](adr/0001-login-token-lifecycle.md) | token 存 localStorage、不代理 refresh——workbench auth 三模块按此实现 |
| [adr/0002-verify-without-sub-comparison.md](adr/0002-verify-without-sub-comparison.md) | 验签不比对 sub 是**知情决策**（2026-08-19 站长拍板）——限制落地前别当 bug 顺手修，也别默认它安全 |

## 已落地（历史留档）

| 文档 | 说明 |
|---|---|
| [workbench-rebuild-plan.md](workbench-rebuild-plan.md) | workbench 重建定稿（2026-08-24 站长签字）；实现已完成，施工记录见 [issues/](../issues/) 0008–0018 |
| [research/naive-ui-console-fit.md](research/naive-ui-console-fit.md) | 定稿前置调研：Naive UI 暗黑 token 对接与分组表格能力（结论已消费） |
| [research/spa-serving-deploy-path.md](research/spa-serving-deploy-path.md) | 定稿前置调研：SPA 伺服与构建部署通路（结论已消费） |
