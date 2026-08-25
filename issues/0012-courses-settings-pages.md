---
id: 12
title: 课程页 + 设置页——线上课程手风琴与 Agent 提示词管理
status: closed
labels: [ready-for-agent]
parent: 8
blocked_by: [10]
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 关闭）

- 课程页：`/api/courses` 手风琴卡片（NCard 点击展开），简介 + 「打开课程 →」外链（`courseUrl` 去尾斜杠规则对齐旧壳）；实测真数据 2 门课、`portal_base_url` 为 None 时提示语路径真实踩到
- 设置页：4 个提示词（DRAFT/PLAN/WRITE_BATCH/RESUME_FALLBACK）查看/编辑/保存覆盖/恢复默认；编辑缓冲与卡片解耦（保存失败不丢输入）；恢复默认加 NPopconfirm 确认（新验收标准，旧壳无确认直接 PUT null）；PUT 契约 value=null 两语义对齐
- typecheck 干净；UI 手感留站长亲手核对

**Blocked by**：`issues/0010-login-shell-router.md`

## 要构建什么

站长在 📚课程 看到门户已上线课程的手风琴卡片列表，展开看简介、新窗口跳门户核对访客视角；在 ⚙️设置 看到各 Agent 提示词的生效状态（默认/已覆盖）与内容，能编辑保存覆盖、一键恢复默认——两个轻量工作区一次交付。

## 验收标准

- [ ] 课程页：`GET /api/courses` 真数据手风琴卡片，展开见简介 + 「打开课程 →」门户外链新窗口（PORTAL_BASE_URL 拼接语义同旧壳）
- [ ] 设置页：`GET /api/settings/prompts` 展示各提示词默认/覆盖状态与内容
- [ ] `PUT /api/settings/prompts/{name}` 保存覆盖生效；恢复默认有确认、可回退
- [ ] 对照旧壳 home 页课程 tab 与设置 tab 功能清单逐条人工核对通过
