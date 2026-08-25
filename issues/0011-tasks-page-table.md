---
id: 11
title: 任务页——高密度表格 + 状态直达
status: closed
labels: [ready-for-agent]
parent: 8
blocked_by: [10]
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 关闭）

- NDataTable 高密度表格落地（size small + striped）：状态徽章（NTag 按调性着色）/ 任务 id（mono）/ 模式 / 创建时间 / 操作列五列；状态 Tab 四组（进行中/待站长办/已就绪/异常，按徽章调性归组）+ 关键词搜索
- STATUS_META 抽 `src/domain/status.ts`（十二态与旧壳逐条一致；注释写明红线「终态判定以服务端 terminal 为准，本表只做展示」）；操作列链接规则对齐旧壳（preview 新窗口 / edit 带参 / 其余详情页）
- **边界修正**：draft 轮询长在 course-form.html（草案收敛 2s 轮询），非任务列表资产——该条验收标准 2026-08-24 挪正到 0013
- 实测：typecheck 干净；`/api/tasks` 真数据 6 条（id/status/gate_mode/created_at）字段对齐；`/tasks` 路由 200
- UI 手感留站长亲手核对（对照旧壳 home 任务 tab 清单）

**Blocked by**：`issues/0010-login-shell-router.md`

## 要构建什么

站长打开 📋任务，一屏高密度表格扫完全部任务（替代卡片堆），状态 Tab 过滤 + 关键词搜索快速定位，状态徽章与旧认知一致，按任务状态从操作列一键直达对应详情页，草案任务「去锁定」带参回新建页，草案会话活跃时列表自动刷新。

## 验收标准

- [ ] `GET /api/tasks` 真数据渲染高密度表格（Naive table 紧凑密度）
- [ ] 状态徽章与跳转语义沿用 STATUS_META，与旧壳完全一致
- [ ] 状态 Tab 过滤 + 关键词搜索
- [ ] 操作列按状态直达：生成中 → `/process/{id}`、待验收 → `/review/{id}`、待闸门 → `/gate/{id}`；草案 → `/course/new?task={id}`（详情页此时可为占位）
- [ ] 「预览课程」外链 `/preview/{id}/` 新窗口打开，不进 SPA 路由
- [ ] 对照旧壳 home 页任务 tab 功能清单逐条人工核对通过
