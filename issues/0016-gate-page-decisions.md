---
id: 16
title: 闸门页——披露逐条裁决到发布上架
status: closed
labels: [ready-for-agent]
parent: 8
blocked_by: [10]
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 关闭）

- 四段卡落地：整课回归（last_quality + 两段式重扫，2s 重载同旧壳节奏）/ 披露命中清单（逐条 fix/remove/waive，已裁决计数徽章）/ agent 复核意见（review_md pre-wrap）/ 放行卡三态（generated 拍板 / gated 等发布 / 其他引导去过程页）
- waive 留证前端先拦（内联红字替代旧壳 alert），服务端 422 同语义兜底；pending>0 放行键禁用；decide/pass 成功后立即重载
- 真数据对齐：现网 completed 任务 gate 端点五字段（status/findings/decisions/review_md/last_quality）全对上；decide/pass 契约逐字核对 main.py 通过
- PlaceholderPage 随本票全退役（九路由全真页面）；typecheck 干净 + 24/24 绿；UI 手感留站长亲手核对

**Blocked by**：`issues/0010-login-shell-router.md`

## 要构建什么

站长进闸门页看到披露扫描发现清单（硬规则 + agent 复核），逐条裁决 fix / remove / waive（waive 强制留证），全部裁决完放行按钮才解锁，闸门通过后触发发布上架，课程到门户访客可见。

## 验收标准

- [ ] `GET /api/tasks/{id}/gate` 渲染披露发现清单（硬规则 + agent 复核）
- [ ] 逐条裁决 `POST .../gate/decide`：fix / remove / waive 三选一
- [ ] waive 强制留证（豁免理由必填）
- [ ] 全部裁决完放行按钮才解锁（不漏项）；`POST .../gate/pass` 通过后可触发发布
- [ ] 对照旧壳 gate 页功能清单逐条人工核对通过
- [ ] 迷雾区（spec 决策 14）：是否上 rowSpan 分组表格按实际数据密度定，不锁形态
