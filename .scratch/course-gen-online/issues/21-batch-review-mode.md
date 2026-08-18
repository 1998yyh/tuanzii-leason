# 21 — 逐批验收模式

Type: ticket
Status: ready-for-agent
Blocked by: 20（批次生成循环）

## 要构建什么

逐批模式的人工把关：每批（3-4 章）完成后服务 defer 挂起并呈现批次报告——各阶段质检结果、章节预览、未决项衔接约束；站长看完放行进下批，或打回附评语让 agent 带反馈重做该批。评语写入 NOTES.md / learning-records，下一批生成读得到、意见能延续。过程页右侧质检面板常驻展示当前批次 phase-1 error/warning 计数与 phase-2 六维等级，质检态势随时可读。

## 验收标准

- [ ] 批次完成 → defer 挂起（18 机制）+ 批次报告页呈现：质检结果 / 章节预览 / 未决项衔接约束
- [ ] 放行 → resume 进下批；打回 + 评语 → 该批带反馈重做
- [ ] 批次评语写入 NOTES.md / learning-records，下批生成实际读取到
- [ ] 质检面板常驻过程页右侧：phase-1 error/warning 计数 + phase-2 六维等级
- [ ] 逐批模式端到端演示：一批放行、一批打回重做、评语延续到下批
