# issues/ —— wayfinder 工单档案

本目录是 wayfinder 工单留档：**workbench 控制台重建旅程（2026-08-20 → 2026-08-24）18 票全部关闭**，仅作历史追溯，不再驱动新工作。

## 旅程结构

| 阶段 | 票 | 产出 |
|---|---|---|
| 地图 | 0001 | 旅程总图，终点 = 定稿方案 + 可点原型 |
| 前置四票 | 0002 基线决策 · 0003 路由表 · 0004/0005 调研 · 0006 原型验收 | 结论全部缝入定稿 |
| 定稿 | 0007 | [docs/workbench-rebuild-plan.md](../docs/workbench-rebuild-plan.md) 站长签字 |
| 施工 spec | 0008 | 拆出十张施工子票 |
| 施工 | 0009–0018 | workbench SPA 落地 + big-bang 切换（各票 Resolution 有验收记录） |

## 阅读指引

- 要「为什么这么设计」→ 看 [docs/workbench-rebuild-plan.md](../docs/workbench-rebuild-plan.md)（权威定稿）与其引用的前置票
- 要「当时怎么验的」→ 看 0009–0018 各票 Resolution 段
- 仍在生效的架构决策 → 在 [docs/adr/](../docs/adr/)，不在本目录
- 历史文档中 `console` 字样一律按 `workbench` 读（2026-08-24 命名拍板）
