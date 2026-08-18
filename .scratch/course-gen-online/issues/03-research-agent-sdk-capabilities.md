# Research: Claude Agent SDK 能力边界

Type: research
Status: resolved

## Question

Claude Agent SDK 能否驱动 teach-yourself-skill 的在线化全流程，并满足两条硬约束（会话挂起/恢复/中途注入输入、实时流式事件输出）？

必须查清的事实：

1. 能否加载本地 skill 目录（`~/.agents/skills/teach-yourself-skill/`）？加载机制是什么？
2. 流式输出暴露哪些事件类型？thinking blocks、tool calls、partial text 能否分别捕获？
3. 会话挂起/恢复/interrupt 机制：agent 跑到一半等用户输入，网页端注入回答后继续，SDK 层面怎么实现？streaming input 模式的能力边界？
4. Python SDK vs TypeScript SDK 的能力差异——这直接决定生成服务技术栈（ticket 06 等着这个结论）。
5. 凭证选项：API key 按量计费 vs 订阅 OAuth，各自的合规边界（自用工具场景）。
6. 长任务稳定性：一次课程生成可能跑几小时、几十轮工具调用，上下文窗口管理和断线恢复怎么做？

## Answer

调研时间 2026-08-17。一手来源：anthropics/claude-agent-sdk-python（PyPI 0.2.139，捆绑 Claude Code CLI 2.1.233）、@anthropic-ai/claude-agent-sdk（npm 0.3.233）的 README 与类型定义源码，以及官方文档（platform.claude.com/docs/en/agent-sdk/*，本网络被墙，经镜像 claudecode.ac.cn 读到的同款中文内容）。

### 1. 加载本地 skill：能，机制明确

**结论：能加载 `~/.agents/skills/teach-yourself-skill/`，有三条路径。**

- skill 是纯文件系统产物（`SKILL.md` + 目录），SDK **不提供编程式注册 API**，只能从受 `setting_sources`（Python）/ `settingSources`（TS）管理的文件系统位置发现。默认 `query()` 会加载 user + project 两个源，扫描 `~/.claude/skills/`、`<cwd>/.claude/skills/` 及 cwd 向上至仓库根的所有 `.claude/skills/`。
- **路径 A（最直接）**：本机 `~/.claude/skills/teach-yourself-skill/` 与 `~/.agents/skills/teach-yourself-skill/` 实测指向同一内容（两路径 ls 结果一致），所以 `setting_sources=["user"]` + `skills=["teach-yourself-skill"]` 即可发现。`skills` 选项（0.2.x/0.3.x 均有）是开启 skill 的唯一入口：传 `"all"` 启用全部、传名字列表精确启用（须与 SKILL.md 的 `name` 或目录名完全一致，通配符会在 connect 时报错）、传 `[]` 全禁。设置 `skills` 时 SDK 自动把 `Skill` 工具加进 allowedTools，不用自己加。
- **路径 B**：`plugins=[{"type": "local", "path": "/abs/path"}]`（Python `SdkPluginConfig` / TS 同名），从任意本地路径加载 plugin 目录（plugin 可捆绑 skills/）。适合把 skill 拷进服务自己的部署目录、不依赖站长 home 目录的场景。
- **路径 C**：把 skill 目录放到课程工作区 `<cwd>/.claude/skills/` 下，走 `"project"` 源——每门课一个 cwd 时天然隔离。
- 注意点：SKILL.md frontmatter 里的 `allowed-tools` 字段**仅在 Claude Code CLI 直连时生效，SDK 下不生效**，工具权限要用 `allowed_tools` / `permission_mode` 控制；`skills` 是上下文过滤器不是沙箱，未列出的 skill 文件仍可被 Read/Bash 读到（别往 skill 里放密钥）。会话 init 的 SystemMessage 带 `skills` 数组，可在启动时断言 skill 真的加载了。

来源：https://platform.claude.com/docs/en/agent-sdk/skills ；https://github.com/anthropics/claude-agent-sdk-python/blob/main/src/claude_agent_sdk/types.py（`skills`/`setting_sources`/`SdkPluginConfig` docstring）

### 2. 流式事件类型：够用，thinking/工具/增量文本可分别捕获

**结论：能。消息类型完整，partial 流默认关闭、需显式开启。**

消息联合类型（Python `Message` / TS `SDKMessage`）：
- `AssistantMessage`：完整响应，content 是 block 列表——`TextBlock`、`ThinkingBlock`（含 `thinking` 文本 + `signature`）、`ToolUseBlock`（id/name/input）、`ToolResultBlock`，还有 `ServerToolUseBlock`（web_search 等服务端工具）。三者天然可分类型捕获。
- `UserMessage`：工具结果回流。
- `SystemMessage`：会话 init（含 skills 列表）、`compact_boundary`（压缩边界）、task 生命周期等子类型。
- `StreamEvent`（TS 名 `SDKPartialAssistantMessage`，`type: "stream_event"`）：**设 `include_partial_messages=True` / `includePartialMessages: true` 后**，逐事件吐原始 API 流：`message_start` → `content_block_start` → `content_block_delta`（`text_delta` 增量文本 / `input_json_delta` 工具入参增量）→ `content_block_stop` → `message_delta` → `message_stop`，之后跟完整的 AssistantMessage。网页端实时打字机效果靠它。
- `ResultMessage`：每个 turn 结束，带 `session_id`、`total_cost_usd`、`usage`、`stop_reason`、`terminal_reason`（`aborted_streaming` 表示被 interrupt）、`deferred_tool_use`。
- 另有 `RateLimitEvent`（限流状态变更，长任务必须监听）、`ConversationResetMessage`、hook 生命周期事件（`include_hook_events=True` 时）。

两个坑：
1. **thinking 文本默认可能拿不到**：`ThinkingDisplay` 类型注明 Opus 4.7+ 默认 `omitted`（只回 signature），要拿到思考文本须配 `thinking={"type": "adaptive", "display": "summarized"}`。
2. **子 agent 的 token 级增量不转发**——StreamEvent 只覆盖主会话；skill 内部若用 Task 工具派子 agent，网页端只能看到子 agent 的完整消息（靠 `parent_tool_use_id` 归属），看不到它们的逐 token 流。

来源：https://platform.claude.com/docs/en/agent-sdk/streaming-output ；types.py / sdk.d.ts 消息类型定义

### 3. 挂起/恢复/中途注入：能，且有官方文档级的完整路径

**结论：三条机制叠加，可完整实现「agent 提问 → 服务挂起 → 网页注入回答 → 继续」与「批次验收」。**

- **机制 A（中途提问首选）：`AskUserQuestion` 工具 + `can_use_tool` 回调**。agent 调用 AskUserQuestion（带 1-4 个问题、每题 2-4 个选项的结构化输入）会触发 `can_use_tool(tool_name=="AskUserQuestion", input, context)`。官方文档原话：**「回调可以无限期保持挂起状态。在你的回调返回之前，执行将保持暂停状态，且仅当查询本身被取消时，SDK 才会取消等待。」** 实现：回调里把问题推到网页（WebSocket/SSE），await 用户答案，然后 `PermissionResultAllow(updated_input={"questions": [...], "answers": {问题文本: 所选 label}})` 返回，agent 继续跑。支持自由文本（答案值直接放用户文本）。Python 侧注意：用独立 `query()` + 有限流时需要一个 dummy PreToolUse hook 保持流打开；用 `ClaudeSDKClient` 空连接 + `client.query()` 发送则不需要这个 workaround。局限：**Agent 工具派生的子 agent 不支持 AskUserQuestion**（skill 若把生成任务派给子 agent，提问只能在主线程做）。
- **机制 B（长等待/批次验收首选）：`defer` 决策 + session resume**。官方文档原话：「如果用户作出响应所需的时间可能长于你的进程能合理保持运行的时间，请返回 defer 钩子决策，这允许进程退出并在以后从持久化的会话中恢复。」跑 3-4 章要挂起几小时等人审的场景走这条：PreToolUse hook 或对自定义 `request_review` 工具返回 `defer` → run 停止、ResultMessage 带 `deferred_tool_use` → 服务进程可以退出 → 用户审完后用 `resume=session_id` 恢复会话继续。
- **机制 C（轻量挂起）：turn 边界停车**。`ClaudeSDKClient`（Python）/ `streamInput()`（TS）保持长连接，agent 每完成一轮产 ResultMessage 后连接空闲；服务在此时挂起，网页提交后 `client.query(回答)` 注入新一轮。无超时问题，但要进程一直活着。
- **打断**：`client.interrupt()` / `query.interrupt()`（仅流式输入模式可用）随时中断当前 turn，中断后可立刻 `query()` 新指令转向。
- 补充：`PermissionRequest` hook 可在 agent 等审批时发外部通知（邮件/IM 催站长来网页答题）。

来源：https://platform.claude.com/docs/en/agent-sdk/user-input ；https://platform.claude.com/docs/en/agent-sdk/streaming-vs-single-mode ；https://platform.claude.com/docs/en/agent-sdk/sessions

### 4. Python vs TS：核心能力对等，差异在边角

**结论：对本服务的关键需求（流式事件、AskUserQuestion/canUseTool、resume/fork、skills、SessionStore、子 agent、沙箱）两版完全对等——两者都是给同一个捆绑 CLI（2.1.233）套壳。差异清单：**

| 维度 | Python (0.2.139) | TypeScript (0.3.233) |
|---|---|---|
| 会话客户端 | `ClaudeSDKClient` 有状态客户端（推荐）+ 独立 `query()` | 只有 `query()`，返回的 `Query` 对象既是 AsyncGenerator 又挂控制方法（interrupt/setModel/streamInput/applyFlagSettings…） |
| interrupt | 仅 `ClaudeSDKClient` 支持，`query()` 不支持 | `query()` 直接支持 |
| 会话持久化 | **永远写盘** | 可 `persistSession: false` 纯内存 |
| Hook 事件 | 10 种（PreToolUse/PostToolUse/PostToolUseFailure/UserPromptSubmit/Stop/SubagentStop/PreCompact/Notification/SubagentStart/PermissionRequest） | 30+ 种（多 SessionStart/SessionEnd/PostCompact/Elicitation/ConfigChange/FileChanged/WorktreeCreate 等） |
| 特有回调 | 无 | `onElicitation`（MCP elicitation 表单）、`onUserDialog`（CLI 阻塞对话框） |
| 沙箱默认 | `failIfUnavailable` 默认 false（沙箱起不来就裸跑+告警） | 默认 true（起不来就失败） |
| 运行时 | Python 3.10+ | Node 18+ |
| 其他 | TS 的 V2 会话 API（createSession）已在 0.3.142 移除，两边现在都只有 query/resume 体系 | — |

**选型建议：Python。** 理由：(a) 项目现有构建链是 Python（build.py/deploy.sh），站长技术栈匹配；(b) `ClaudeSDKClient` 的「connect 空流 + 多次 query」形态比 TS 的 Query 生成器更贴合「服务常驻、按批次注入指令」的服务端模型；(c) 本服务用不到 TS 独有的 elicitation/onUserDialog。唯一要绕的坑是 Python `query()` 不支持 interrupt——全程用 `ClaudeSDKClient` 即可。

来源：https://platform.claude.com/docs/en/agent-sdk/python 与 /typescript 参考页；两个仓库的类型定义源码对比

### 5. 凭证：API key 是合规路径；订阅 OAuth 条文禁止、实践灰色

**结论：自建在线服务应配 `ANTHROPIC_API_KEY`（按量）。订阅 OAuth 在条文上明确禁止用于 Agent SDK，虽 2026-06 起执行暂停、实际仍从订阅额度扣，但属于"随时可被无通知封禁"的灰色态。**

- 官方 Agent SDK overview 原话：「除非事先获得批准，否则 Anthropic 不允许第三方开发者为其产品（包括基于 Claude Agent SDK 构建的 Agent）提供 claude.ai 登录或速率限制。请改用 API 密钥身份验证方法。」
- Claude Code 法律与合规页（2026-02-19 更新）原话：「OAuth authentication (used with Free, Pro, and Max plans) is intended exclusively for Claude Code and Claude.ai. Using OAuth tokens obtained through Claude Free, Pro, or Max accounts in any other product, tool, or service — including the Agent SDK — is not permitted and constitutes a violation of the Consumer Terms of Service.」服务端已有强制（报错 "This credential is only authorized for use with Claude Code"）。
- 2026-05 曾宣布 06-15 起 Agent SDK/`claude -p` 用量从订阅池拆到独立月度额度（Pro $20 / Max $100-200），**生效当天宣布无限期暂停**：「Claude Agent SDK, claude -p, and third-party app usage still draw from your subscription's usage limits」，截至 2026-07 底无新方案。
- 自用场景判定：条文按字面覆盖「任何其他 product, tool, or service」——站长自建的在线生成服务即便只给自己用，也在字面禁止范围内；当前实践上能跑、从订阅扣量，但 Anthropic 保留无通知执行权。几小时级课程生成是重负载，恰好是他们要拆出去计费的画像，风险最高。
- 配置方式：API key 走 `ANTHROPIC_API_KEY` 环境变量（子进程从环境读），或 `ANTHROPIC_BASE_URL` 走代理；另有 Bedrock/Vertex 云厂商路径。OAuth 路径是 `claude setup-token` 拿长期 token 配 `CLAUDE_CODE_OAUTH_TOKEN`——仅记录，不建议用。

来源：https://platform.claude.com/docs/en/agent-sdk/overview ；https://platform.claude.com/docs/en/agent-sdk/hosting（身份验证与密钥节）；Claude Code legal-and-compliance 页（经 https://yage.ai/share/claude-code-subscription-not-a-developer-credential-en-20260321.html 转引并多源交叉验证）；https://thenewstack.io/anthropic-pauses-claude-agent-sdk-subscription-change/

### 6. 长任务：能扛，官方有明确的托管模式与自救手段

**结论：几小时、几十轮工具调用的会话是官方文档覆盖的标准场景（hosting 页"长时间运行的会话"/"混合会话"模式），上下文自动压缩 + 会话落盘 + SessionStore 镜像三件套兜底。**

- **上下文管理**：CLI 自动 compaction，触发时流里出 `compact_boundary` SystemMessage（含 trigger=auto/manual、pre/post tokens）；`PreCompact` hook 可观测；`client.get_context_usage()` 可查实时上下文占比和 autoCompact 阈值；`betas=["context-1m-2025-08-07"]` 可开 1M 上下文（Sonnet 4/4.5）。压缩是「会话内」行为，resume 后读的是压缩后的历史。
- **断线/崩溃恢复**：会话 JSONL 实时落本地盘（`~/.claude/projects/` 或 `CLAUDE_CONFIG_DIR` 下），进程挂了拿 `session_id` 用 `resume` 恢复；`resume_session_at` + `resume_drops_turn` 支持精确回退到某条消息重跑。`session_store`（Python/TS 均有，S3/Redis/Postgres 适配器）把 transcript 镜像到外部存储，实现跨主机恢复——官方"混合会话"模式原话就是为「需要数小时暂停和恢复的深度研究」设计的。注意 SessionStore 只镜像 transcript，不镜像 cwd 产物和 CLAUDE.md（课程文件在 courses/ 目录里，本来就持久，不受影响）。
- **看门狗与限流**：`max_turns` / `max_budget_usd` 双保险防失控；`RateLimitEvent` 监听限流；hosting 页已知局限明确写着「无顶层会话超时、长会话内存增长（建议定期回收子进程）、大规模并行子 agent 扇出会触发速率限制（拆小批次）」。资源基线：每 agent 1 GiB 内存 / 5 GiB 磁盘 / 1 CPU 起步。
- **文件级后悔药**：`enable_file_checkpointing=True` + `client.rewind_files()` 可把 agent 改过的文件回滚到任一用户消息时点——返工章节时有用。

来源：https://platform.claude.com/docs/en/agent-sdk/hosting ；https://platform.claude.com/docs/en/agent-sdk/session-storage ；https://platform.claude.com/docs/en/agent-sdk/sessions ；types.py（`resume_session_at`/`session_store`/`enable_file_checkpointing` docstring）

### 总体结论

**Agent SDK 能扛起这个服务，推荐 Python 版。** 三条硬需求全部有官方一手机制：skill 加载（`setting_sources`+`skills` 或 local plugin）、流式事件（`include_partial_messages` 的 StreamEvent + ThinkingBlock/ToolUseBlock 分类捕获）、挂起/恢复/注入（AskUserQuestion+canUseTool 无限期挂起、defer+resume 跨进程恢复、ClaudeSDKClient turn 边界注入、interrupt 打断），长任务有自动压缩+落盘+SessionStore 托管文档背书。

**最大风险点是凭证合规，不是技术**：订阅 OAuth 被 2026-02 消费者条款字面禁止用于 Agent SDK，2026-06 的计费拆分虽暂停但随时可能重启——自用服务应直接上 API key 按量计费，并在架构上把凭证做成可替换的环境变量。次要风险：(1) thinking 文本在 Opus 4.7+ 默认只给签名，要显式 `display: "summarized"`；(2) 子 agent 无 token 级流式增量、也不支持 AskUserQuestion——skill 若重派生子 agent，网页端的"过程可见"和"中途提问"都会降档，建议约束 skill 在主线程跑生成主流程；(3) Python 独立 `query()` 不支持 interrupt，必须全程 `ClaudeSDKClient`。

### 补充（2026-08-18，选型再确认）

消解 06 后站长两连问：为什么不用裸 LLM 接口、为什么不用 Claude Code CLI 驱动。答疑结论维持本 ticket 选型：(a) 裸 Messages API 只有一问一答，挂起状态机/工具循环/skill 机制全要手写，等于自制迷你 Claude Code；(b) CLI headless 的 stream-json 确实流得出 thinking/tool_use（与 SDK 同引擎，thinking 全文同样受 `display` 规则限制），但事件格式随 CLI 版本漂移、无稳定承诺，服务还得当子进程保姆；SDK 是同引擎的语义版本化库 API。**站长明确拍板：不使用 Claude Code CLI 子进程驱动路线，裸 LLM 接口路线亦排除——驱动方式锁定 Agent SDK（Python）。**
