---
id: 13
title: 新建页——开课表单到锁定点火
status: closed
labels: [ready-for-agent]
parent: 8
blocked_by: [10]
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 关闭）

- 三阶段生命周期落地：form（九字段表单 + gate_mode 二选一卡片，默认 batch 对齐旧壳）→ polling（2s 轮询等交稿，`onScopeDispose` 自动停）→ editor（MISSION/SPEC 双稿编辑、保存、锁定跳过程页）
- draft 轮询资产过继（自 0011 挪正）：session_done 停轮询灌编辑器 / deferred 指路过程页答题 / failed 提示弃单；收敛中不灌编辑器（防半成品覆盖，旧壳注释同）
- `?task=` 带参恢复三分支（session_done 进编辑器 / drafting 挂轮询 / 其他状态指路过程页）
- **embed 模式退役**（旧壳 iframe 内嵌产物，SPA 无 iframe 可嵌）——表单页永远独立路由
- typecheck 干净 + 16 绿；UI 手感留站长亲手核对（真发一次草案会话）

**Blocked by**：`issues/0010-login-shell-router.md`

## 要构建什么

站长在 ✚新建 填开课表单发起草案会话收敛 MISSION/SPEC，草案产出后在线编辑到满意，二选一 gate_mode（auto 锁定即点火 / batch 逐批验收）后锁定，跳转过程页盯生产线；从任务页「去锁定」带 `?task={id}` 进来能载入既有草案接着改。

## 验收标准

- [ ] 开课表单提交发起草案会话（`POST /api/tasks/draft`）
- [ ] 草案产出后在线编辑 MISSION/SPEC 并保存（`GET`/`PUT /api/tasks/{id}/draft`）
- [ ] draft 轮询语义保留：草案会话收敛中 2s 轮询等交稿（旧壳 `pollDraft` 资产，长在新建页而非任务列表——2026-08-24 从 0011 挪正）
- [ ] gate_mode 二选一后锁定（`POST .../lock`）；auto 模式锁定即点火
- [ ] 锁定成功跳 `/process/{id}`
- [ ] `?task={id}` 带参编辑正确载入既有草案
- [ ] 对照旧壳 course-form 页功能清单逐条人工核对通过
