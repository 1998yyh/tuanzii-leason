# 17 — 中途提问：挂起与注入恢复

Type: ticket
Status: ready-for-agent
Blocked by: 16（过程页事件流）

## 要构建什么

硬需求的落地：agent 生成中缺信息时通过 AskUserQuestion 提问，服务经 `can_use_tool` 回调无限期挂起会话（进程保持健康、事件流不断），结构化问题（1-4 题、每题 2-4 选项或自由文本）推到过程页右侧提问框；站长答完提交，答案经 `PermissionResultAllow(updated_input=...)` 注入会话，agent 从原上下文无缝继续——远程回答替代擅自假设。

## 验收标准

- [ ] `can_use_tool` 回调挂起期间：服务进程健康、SSE 事件流保持连接
- [ ] 问题结构（题面 / 选项 / 自由文本标记）持久化落库，刷新页面问题不丢
- [ ] 站长提交答案后经 `updated_input` 注入，agent 从原会话恢复继续，上下文不丢
- [ ] 提问框出现在过程页右侧（交互参照 prototype），答题后收起、时间线继续滚动
- [ ] 端到端演示：触发一个必问问题的测试会话 → 网页答完 → 会话继续跑完
