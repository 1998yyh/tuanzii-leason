---
id: 15
title: 验收页——批次放行/打回
status: closed
labels: [ready-for-agent]
parent: 8
blocked_by: [10]
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 关闭）

- 批次报告落地：批次卡（第 N+1 批 + verdict 徽章 + state 徽章 + 章节衔接 + contentHash 前 12 位）+ NOTES 尾部（pre-wrap 虚线框）
- 站长拍板卡仅 deferred 出现（pendingReview 语义对齐）；打回评语必填前端把守；操作后 1.5s 重载（旧壳同节奏）；过程页跳转链接两态齐全
- 实测真数据：现网 deferred 任务 3 批次、chapters num/title 字段对齐、notes_tail 600 字——正好待验收态，可真点拍板卡
- typecheck 干净；rowSpan 分组未上（3 批次无密度压力，迷雾区按票约定不锁）；UI 手感留站长亲手核对

**Blocked by**：`issues/0010-login-shell-router.md`

## 要构建什么

站长进验收页看到批次列表（每批章范围、状态、已跑轮次），放行一键续跑生产线，打回必须留评语（进 NOTES.md 供返工），操作后状态即时可见。

## 验收标准

- [ ] `GET /api/tasks/{id}/batches` 渲染批次列表（章范围 / 状态 / 轮次）
- [ ] 放行：`POST .../batches/approve` 续跑生效
- [ ] 打回：`POST .../batches/reject` 强制评语（空评语不可提交）
- [ ] 操作后状态即时刷新
- [ ] 对照旧壳 review 页功能清单逐条人工核对通过
- [ ] 迷雾区（spec 决策 14）：是否上 rowSpan 分组表格按实际数据密度定，不锁形态
