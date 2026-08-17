# Research: 单课生成成本与时长估算

Type: research
Status: resolved

## Question

跑完一门课的 token 消耗、时长、费用是什么量级？这决定异步架构设计（要不要任务队列、并发限制、超时策略）和预期管理。

调查方法：

1. 统计 `courses/rag/` 的实际数据：16 章成品的字数分布、workspace/ 里的生成痕迹（learning-records/、quality/ 报告的返工轮次）。
2. 对照 teach-yourself-skill 的流程（每章：生成 → Humanizer → 三阶段质检 → 可能返工；批次 3-4 章；整课回归），估算每章和整课的 LLM 调用次数与 token 量级。
3. 查 Claude API 当前定价，算一门课的费用区间。
4. 给出时长估算（串行跑完一门 16 章课要几小时级别）和异步架构建议。

## Answer

### 实际数据统计（courses/rag 为主，langchain-langgraph 对照）

**rag 课（16 章，墙钟 2026-07-28 → 07-29 约两天，人在环 Claude Code 会话）**

每章有效字符（learning-records 实测；口径 = 去 Markdown 标记/YAML/空白，见 workspace/scripts/count-effective-chars.mjs）：

| 章 | 有效字符 | 章 | 有效字符 |
|---|---|---|---|
| 01 | 8483 | 09 | 7142 |
| 02 | 8347 | 10 | 7100 |
| 03 | 8051 | 11 | 6363 |
| 04 | 8107 | 12 | 11103 |
| 05 | 7628 | 13 | 12908 |
| 06 | 7256 | 14 | 11808 |
| 07 | 7407 | 15 | 14661 |
| 08 | 6889 | 16 | 9433 |

- 合计 **142,686 有效字符**，平均 8,918/章（min 6,363 / max 14,661）；md 原始字符（wc -m 含标记空白）合计 173,062，平均 10,816/章。
- 注意：spec 建议值 12000 **实际从未达到**——批次 1 校准后落地为「8000-8500 达标，<7500 补写」；16 章 9433 低于建议值但复核确认内容完整后接受。线上服务的字数预期应按 8-9k/章有效字符定，不要按 12k 排期。
- 批次：5 批（4+4+3+3+2）。phase-2 报告 2 份（01-04 标杆批次 ready 90/100；05-16 统一验收 ready 90.25/100）；phase-3 报告 2 份；phase-1 每批必跑（确定性脚本，零 LLM）。
- 返工轮次：批次 1 审校内修复 2 个 major（02 章代码省略隐患、04 章 recursiveSplit 空串 bug）；统一验收修复 4 个 major（07 章 BM25 预期输出、08 章 reranker 单 logit 陷阱、15 章 Vue reactive 流式 bug 等）+ 4 个 minor。Humanizer 每批执行（最重一次：11 章破折号 30→6）。**全课无整章重写、无 reject——一次性 ready 是常态，返工以定向修复为主**。
- 代码实测密度高：pgvector Docker、BM25 手算、reranker logits、Playwright E2E、vitest、Docker Compose 全部真跑，每批 2-6 个沙箱验证循环，且多次靠实测抓到真 bug。
- 附加产物：workspace 文档（MISSION/SPEC/蓝图/RESOURCES/NOTES ≈ 2.5 万字符）+ 实战项目 PRD/BE-TD/FE-TD（≈1 万字符）+ 术语表 glossary（2.5k 字符）+ 5 份批次记录（≈7.9k 字符）。

**langchain-langgraph（15 章，07-27 → 07-28/29）对照**

- md 原始字符合计 137,558，平均 9,170/章，与 rag 同量级。
- 3 份批次记录、4 份 phase-2 报告、2 份 phase-3 报告；sandbox/ 留存 16 个 verify 脚本——代码验证循环比 rag 更多。
- 节奏一致：批次 1 完整质检闭环做标杆，后续批次只跑正文+Humanizer+phase-1，phase-2/3 推迟到全课统一验收。

### token 估算（粗估，±50% 都属正常）

换算基准：中文 1 字 ≈ 1.0-1.5 token，取 1.2（正文混 TS 代码会略低）。每章正文输出 ≈ 10.8k 原始字符 ≈ 13k token。

每章生命周期各环节（依 SKILL.md：蓝图组装 → 写 md → 代码实测 → 渲染 → Humanizer → phase-1 → phase-2 → phase-3 → 可能返工）：

| 环节 | LLM 轮数 | 输入量级 | 输出量级 | 说明 |
|---|---|---|---|---|
| 上下文组装 + 写正文 | 2-3 | 每轮 15-30k（蓝图章节 + 写法指引 1-2 份 + 风格档 + 前后章摘要 + 来源片段），多轮累计 40-70k | 合计 ≈13k（正文） | 输入含多轮重发上下文 |
| 代码实测循环 | 2-6 | 每轮 10-30k（工具回读滚动增长） | 每轮 1-3k | rag 课每批 2-6 个沙箱脚本 |
| Humanizer 重写 | 1-2 | ≈16k（全文 13k + humanizer skill ≈2-3k） | ≈13k（重写全文） | 每章必做 |
| phase-1 确定性检查 | 0 | — | — | 纯脚本，零 LLM |
| phase-2 量规审校 | 批次级 1-2（摊每章 ~0.5） | 批次 3-4 章全文 40-55k + 量规 ≈3k | 报告 3-6k | 摊每章输入 ≈15k |
| phase-3 体验检查 | 批次级 2-4（摊每章 ~1） | 浏览器工具循环 | 小 | 摊每章输入 ≈8k |
| 返工（实测 16 章共 6 major + 若干 minor） | 0-2 | 15-25k | 3-8k | 定向修复 + 重跑 phase-1 |

三档汇总（粗估）：

- **每章**：8-15 轮 LLM 调用；输入 ≈100-200k token（agent 多轮重发口径；去重后的唯一内容输入仅 40-60k，其余是重复上下文，命中 prompt cache 后计费大减）；输出 ≈35-55k token。
- **每批次（3-4 章 + 批次级质检）**：30-50 轮；输入 ≈0.35-0.7M；输出 ≈0.13-0.2M。
- **整课（16 章）**：章节级合计输入 1.6-3.2M、输出 0.56-0.88M；再加课程级一次性工作——MISSION/SPEC/蓝图/来源包/PRD/BE-TD/FE-TD 设计（输出 ≈45k、输入含检索与多轮确认 150-300k）、整课回归 phase-2/phase-3（输入 200-300k、输出 ≈15k）、术语表与首页（输入 ≈30k、输出 ≈3k）。**合计：输入 ≈2-3.5M token、输出 ≈0.6-0.95M token，中值约输入 2.5M / 输出 0.8M。**

### 费用区间（2026-08 定价）

Sonnet 4.5：$3 / $15（每 M token 输入/输出）；Opus 4.5：$5 / $25；Haiku 4.5：$1 / $5。缓存命中 = 输入价 10%；Batch API 五折（不适合交互式质检循环）。

| 情形 | 计算 | 单课费用 |
|---|---|---|
| Sonnet 为主 · 下限 | 2.0M×$3 + 0.6M×$15 | ≈$15 |
| Sonnet 为主 · 上限 | 3.5M×$3 + 0.95M×$15 | ≈$25 |
| Opus 为主 · 下限 | 2.0M×$5 + 0.6M×$25 | ≈$25 |
| Opus 为主 · 上限 | 3.5M×$5 + 0.95M×$25 | ≈$41 |
| Sonnet + 充分 prompt cache（输入 50-70% 命中按 10% 价） | — | ≈$10-18 |

**结论：一门 16 章课 ≈ $15-40（约 ¥110-290）；混合策略（Sonnet 写作 + Opus 审校）落在 $18-28。成本不是架构瓶颈，时长才是。**（现有两门课实际跑在 Claude Code 订阅里，无按量计费；以上是 API 等价折算。）

### 时长估算

- 每章 8-15 轮 × 30-90s/轮 ≈ 4-22 分钟，中位 ~10-12 分钟/章（含脚本/浏览器工具等待）。
- 串行 16 章 ≈ 3-6 小时；加课程级设计（蓝图/PRD/TD）与统一回归 ≈ 0.5-1.5 小时；**无人值守串行整课 ≈ 4-8 小时**。
- 实际参照：rag 课与 langchain 课墙钟均约 2 天（含人工确认等待、分时段工作）。服务化去掉人工等待后 4-8 小时是合理预期；对外 SLA 建议承诺 24 小时留余量。

### 架构建议

1. **MVP 单进程 async 任务够用**：一门课 = 一个长任务，内部批次串行。三个硬性要求：批次级 checkpoint 断点续跑（workspace/learning-records 天然就是 checkpoint 形态，批次失败从批次头重跑而非整课重来）；任务超时按小时计（8-12h），单 LLM 调用 5-10 分钟超时 + 指数退避；进度以事件流（SSE）透出「批次 n/5 · 章节 m · 当前阶段」。
2. **多用户就必须排队**：第二门课同时进来即需队列（PG `SKIP LOCKED` 或 BullMQ 均可）。worker 并发 1-2 门课足够——一门课几小时烧 2-3M token，串行速率远低于常规 Tier 限额，2 门并行也安全；不要为吞吐把单课内部拆并行（见下条）。
3. **课程内章节不可并行**：蓝图组装要求读批次前后章草稿（批次边界衔接）；伏笔回收链是硬顺序依赖（rag 实测：03→08、04→13、06→14）；phase-2 以批次为 scope 出跨章证据；术语一致性跨章检查。可并行的只有 phase-3 截图、术语表生成、以及不同课程之间。
4. **保留人工闸门**：skill 默认人工发布闸门（course.json status=manual-review 即现成状态机）；蓝图/技术栈确认（两门课都有用户拍板环节：TS/Express/Vue 选型）建议做成线上第一个暂停点——生成前确认一次，之后全自动跑到 manual-review 再通知人工。
5. **失败策略沿用 skill 规则**：连续 3 轮 blocker 停自动返工转人工；phase-1 内容哈希绑定 phase-2 报告，内容变了旧报告作废从 phase-1 重跑。

Sources:

- [BenchLM — Claude API Pricing (August 2026)](https://benchlm.ai/anthropic/api-pricing)
- [BenchLM — Claude Opus 4.5 Benchmarks, Pricing & Speed](https://benchlm.ai/models/claude-opus-4-5)
- [PricePerToken — Claude Sonnet 4.5 API Pricing](https://pricepertoken.com/pricing-page/model/anthropic-claude-sonnet-4.5)
- [PricePerToken — Claude Opus 4.5 API Pricing](https://pricepertoken.com/pricing-page/model/anthropic-claude-opus-4.5)
- [CometAPI — The Guide to Claude Opus 4 & 4.5 API Pricing in 2026](https://www.cometapi.com/the-guide-to-claude-opus-4--4-5-api-pricing-in-2026/)
