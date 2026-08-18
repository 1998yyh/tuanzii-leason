# 18 — 任务持久化与 defer/resume

Type: ticket
Status: ready-for-agent
Blocked by: 15（SDK 会话与事件模型）

## 要构建什么

长任务的生命线：一门课一个任务记录（session_id / 状态 / 批次 checkpoint / 质检记录）持久化到 SQLite（标准库 sqlite3）。批次等站长审核时用 defer 决策挂起——服务进程可以退出，几小时后站长回来，凭 session_id 调 SDK resume 从持久化会话续跑；服务崩溃或重启后，启动扫描未完成任务自动续命。4-8 小时的课不再占用一个必须活着的进程。

## 验收标准

- [ ] SQLite 任务表字段齐：session_id / 任务状态 / 批次 checkpoint / 质检记录
- [ ] defer 决策落地：批次挂起 → 进程退出 → 回来 resume 从原会话续跑
- [ ] 服务启动扫描未完成任务，凭 session_id 自动 resume
- [ ] 演练：kill 服务进程再重启，任务不丢、已完成批次不重复执行
- [ ] 任务状态变化与 15 的事件模型联动（过程页能看到任务级状态）
