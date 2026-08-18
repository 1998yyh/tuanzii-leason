# 技术栈与驱动架构选型

Type: grilling
Status: resolved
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

## Answer

两轮 grilling，五项全部敲定：

1. **技术栈 = Python**：FastAPI + claude-agent-sdk（ClaudeSDKClient 贴合常驻服务形态；项目有 build.py 传统）。validate-course.mjs 保持零依赖黑盒调用。~~08 渲染器的语言与此同栈（Python）~~ —— **已被 08 更正为 Node，见文末更新**。
2. **进程架构 = 单进程 async** + 批次 checkpoint 断点续跑。不上任务队列（站长自用、并发 1-2 课，YAGNI）。任务超时按 04 结论 8-12h 计。
3. **会话状态存储 = SQLite**（标准库 sqlite3，零第三方依赖）。任务表存 session_id / 状态 / 批次 checkpoint / 质检记录。重启恢复 = 启动时扫未完成任务，凭 session_id 调 SDK resume（03 已确认跨进程 resume 可行）。
4. **凭证 = API key**（接受 03 合规结论，订阅 OAuth 被 2026-02 条款字面禁止）。环境变量注入，不进仓库。
5. **skill 引用 = vendor 进服务仓库** + 记录上游 hash（05 建议；可控可复现，代价是手动跟进上游更新）。

## 更新（2026-08-18，被 08 更正第 1 条尾句）

**渲染器语言 = Node，不是 Python。** 08 查明 skill 里已有现成的零依赖 Node 渲染器 `render.mjs`（216 行），且服务为 `validate-course.mjs` 本就甩不掉 Node ≥18 运行时——render.mjs 搭同一个运行时零成本，移植 Python 省不掉 Node 却净多一份工 + 移植回归风险。故服务形态从「纯 Python」修正为「**Python 主栈（FastAPI + claude-agent-sdk）+ 一个 Node 运行时（驮 render.mjs + validate-course.mjs）**」。其余四条不变。详见 [渲染管线决策](08-grilling-rendering-pipeline.md)。
