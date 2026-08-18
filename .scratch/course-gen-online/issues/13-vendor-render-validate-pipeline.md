# 13 — vendor 渲染校验管线与退出码分流

Type: ticket
Status: ready-for-agent
Blocked by: 无 —— 可立即开始

## 要构建什么

把 teach-yourself-skill 的两个 Node 脚本搬进服务、包成可调用的确定性管线：render.mjs 负责 md → 课程页 HTML（agent 只写 md、脚本产 HTML），validate-course.mjs 对渲染产物做结构硬卡。服务侧提供统一管线入口：喂一个课程目录，跑渲染 → 跑校验 → 按退出码返回三态（放行 / 打回 / 运行错误）。这张票完成后，渲染校验这件最机械的事彻底脱离 agent，任何调用方都能拿到稳定裁决。

## 验收标准

- [ ] render.mjs vendor 进 `service/`：补上 vendor delta（成品比渲染输出多的一行 course.js 引用）、记录上游 commit hash / 日期（沿用 humanizer-dependency.md 的版本记录约定）
- [ ] validate-course.mjs vendor 进 `service/` 并记上游 hash；加 wrapper 固定命令行接口（`node validate-course.mjs <course-root>` 的 0/1/2 退出码语义当强契约消费）
- [ ] vendor 后跑上游 `validate-course.test.mjs` 回归通过（注意走 `~/.agents` 真实路径，`~/.claude` 是符号链接）
- [ ] render 对 `courses/rag/` 的 workspace 真实 md 渲染，输出与现有成品近字节一致（快照核对）
- [ ] Seam 2 分流测试（不重测 validate 本身，只测服务消费）：已知合法课程退出码 0（含 warning）→ 放行；已知坏结构课程退出码 1 → 打回；构造运行错误退出码 2 → 报运行错误
- [ ] phase-1 报告落盘与 contentHash 绑定语义保留（哈希不一致则 phase-2 失效）
- [ ] 上游同步流程一句话说明写进 vendor 记录（同步须重跑上游测试）
