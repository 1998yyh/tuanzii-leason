# docs/ —— 设计文档区

## 生效中（改动代码前先读）

| 文档 | 决策 |
|---|---|
| [adr/0001-login-token-lifecycle.md](adr/0001-login-token-lifecycle.md) | token 存 localStorage、不代理 refresh——workbench auth 三模块按此实现 |
| [adr/0002-verify-without-sub-comparison.md](adr/0002-verify-without-sub-comparison.md) | 验签不比对 sub 是**知情决策**（2026-08-19 站长拍板）——限制落地前别当 bug 顺手修，也别默认它安全 |
