# 技术栈与驱动架构选型

Type: grilling
Blocked by: 03

## Question

生成服务的技术栈与进程架构怎么定？

待 03 的 SDK 结论回来后，与站长对齐：

1. **技术栈**：Python（FastAPI）+ Python Agent SDK，还是 Node/TS + TS Agent SDK？项目传统是 Python 标准库（build.py），但 SDK 能力差异可能强制选型。
2. **进程架构**：单进程异步任务 vs 任务队列 + worker？取决于 04 的时长估算。
3. **会话状态存储**：挂起的 agent 会话状态放哪（内存/SQLite/文件）？重启恢复策略？
4. **凭证方案**：API key vs 订阅 OAuth，结合 03 的合规结论。
5. **skill 引用方式**：05 已给出建议——vendor 进服务仓库并记录上游 hash（可控、可复现，代价是手动跟进上游更新）。一并拍板。

**已到位的输入材料**（消解前先读）：

- 03 的 SDK 结论：核心能力 Python/TS 对等，research 建议 Python（ClaudeSDKClient 贴合常驻服务形态）；凭证**必须 API key**——订阅 OAuth 被 2026-02 条款字面禁止用于 Agent SDK（第 4 条事实上已被 03 回答，拍板时确认接受即可）；流式用 include_partial_messages，挂起用 canUseTool 回调 + defer/resume。
- 04 的架构建议：MVP 单进程 async + 批次 checkpoint 断点续跑；多用户才需队列（并发 1-2 课）；课程内章节不可并行（伏笔链 + 批次质检 scope）；任务超时按 8-12h 计。
- 05 的脚本清单：validate-course.mjs 零依赖可当黑盒调用（含函数级 API），build.py 是发布闸门后的确定性一步。
