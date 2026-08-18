# 15 — SDK 会话驱动与事件模型

Type: ticket
Status: ready-for-agent
Blocked by: 12（服务骨架）

## 要构建什么

生成服务的发动机：用 Claude Agent SDK 的 `ClaudeSDKClient`（全程不用 `query()`——它不支持 interrupt）驱动带 teach-yourself-skill 的会话。跑通一次最小会话（例如让 agent 读完 skill 后汇报就绪），过程中产出的思考摘要 / 工具调用 / 文本增量全部分类落成统一事件模型存进 SQLite，事后可查询。后续所有 HITL 能力（提问挂起、批次验收、恢复续跑）都长在这个封装上。

## 验收标准

- [ ] `ClaudeSDKClient` 封装就位：vendored skill 加载（`plugins=[{"type":"local",...}]` 或 `setting_sources` + skills 两种路径择一落地），会话 init 用 SystemMessage 断言 skill 已加载
- [ ] `include_partial_messages=True` 流式增量（增量文本 / 工具入参增量）
- [ ] thinking 配 `{"type":"adaptive","display":"summarized"}`（Opus 4.7+ 默认只给签名，不配拿不到思考文本）
- [ ] AssistantMessage 的 block 分类捕获（ThinkingBlock / ToolUseBlock / TextBlock）→ 统一事件模型（思考 / 工具 / 质检 / 正文四类，03 敲定的信号集）落 SQLite 事件表
- [ ] 超时（8-12h）与预算（max_turns / max_budget_usd）双保险挂进封装，失控任务被兜住
- [ ] `ANTHROPIC_API_KEY` 走环境变量注入，不进仓库
- [ ] 凭证缺失 / SDK 异常有清晰报错，不崩服务进程
- [ ] 端到端演示：服务端触发最小会话跑完，事件按类型落库可查
