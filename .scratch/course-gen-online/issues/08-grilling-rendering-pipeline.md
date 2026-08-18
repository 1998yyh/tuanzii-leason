# 渲染管线决策：自建渲染器 vs Agent 直写 HTML

Type: grilling
Status: resolved

## Question

05 调研发现：teach-yourself-skill 声称「HTML 由 Markdown 渲染生成」，但仓库里**根本没有渲染脚本**——example 课的 HTML 是 agent 按 assets/ 的 shell 约定逐章手写的（wiki 术语 → tooltip span、mermaid 块 → figure 卡片、注入章节导航/目录/页脚，这些转换规则只存在于 agent 的隐式行为里）。

在线化服务必须二选一（或混合）：

1. **自建确定性渲染器**：反向工程 example 的转换规则，写成脚本（Node/Python）。好处：渲染结果可复现、风格全课统一、agent 只管写 Markdown 更省 token；坏处：一次性开发工作量，规则要跟随课程模板演进。
2. **Agent 直写 HTML**：维持现状，agent 每章写 md + 手写 HTML，validate-course.mjs 做结构回归。好处：零前期开发；坏处：每章多烧一份输出 token、风格一致性靠 agent 自觉、phase-1 只能查结构查不出风格漂移。
3. **混合**：渲染器管骨架（导航/目录/页脚/卡片包装），正文内容块由 agent 写 HTML 片段嵌入。

注意与 06（技术栈选型）联动：若自建渲染器，用哪门语言写跟服务技术栈同决策。

**已到位输入（06 已关闭）**：服务技术栈 = Python（FastAPI + claude-agent-sdk）——若选自建渲染器，语言即 Python，可用成熟 markdown 库（第三方依赖不受零依赖红线约束，那条只限制门户）。

## Answer

四问敲定，渲染管线走**方案 1（自建确定性渲染器）**——但「自建」收敛为**采用 skill 里现成的 `render.mjs`**，不是从零反向工程。方案 2（agent 直写 HTML）淘汰、方案 3（混合）淘汰（没有 render.mjs 渲染不了的块，用不着 agent 补 HTML 片段）。

- **Q1 = A（生成时渲染，服务侧）**：md→HTML 在生成服务里跑完，build.py 一行不改——它只管净化拷贝成品 HTML，不碰渲染。
- **Q2 = 是**：渲染产物必须过 `validate-course.mjs` 才准进批次验收/发布闸门，结构回归照旧硬卡。
- **Q3 = agent 只写 md、render.mjs 产 HTML**：降低 agent 认知负担，让它专注内容、不分心手搓 HTML 结构，反而提升正文质量（站长拍板理由）。
- **Q4 = Node**：直接抬现成的 `render.mjs`，**不移植 Python**；与 `validate-course.mjs` 共用同一个 Node ≥18 运行时。

### 决定性事实（探查已查明，塌缩了成本估算）

08 立题时以为「渲染器不存在、自建 = 数周反向工程那些硬骨头（wiki `[[term]]` tooltip、mermaid figure 包裹、注入 header 时长、sidebar、footer、跨文件 glossary）」——**这个前提是错的**：

- **render.mjs 已存在**：`courses/rag/workspace/scripts/render.mjs`，216 行零依赖 Node ESM，吃 `course.json` + `lessons/*.md`，产出与成品 HTML **近字节一致**。转换规则分三层——Tier-1 正则（标题顺序 id `h-N` / 代码块 class `pre.code`+`code.lang-X` / mermaid fence→`div.mermaid` / 链接强制 `_blank` / HTML 转义）、Tier-2（本章 TOC 累积 H2 + 页面模板 shell）、Tier-3（读 course.json lessons 顺序产 prev/next 导航）。
- **那些「硬骨头」在这门课里根本不存在**：figure 卡片 / 复制按钮 / 表格滚动是 `course.js` **运行时** JS 干的（不归渲染器）；wiki tooltip、注入时长、sidebar、footer、跨文件 glossary 压根没实现。
- 所以自建成本从「数周」塌缩成「**抬 216 行现成脚本 + 打一行补丁**」。唯一 delta：render.mjs 输出比成品少一行 `<script src="../assets/course.js" defer></script>`，vendor 时补上。

### 落地

- `render.mjs` 与 `validate-course.mjs` **一起 vendor** 进服务仓库、记上游 hash（跟 06 第 5 条 vendor skill 策略一致）。
- 服务形态修正为「**Python 主栈 + 一个 Node ≥18 运行时**」：Python（FastAPI + claude-agent-sdk）跑编排，Node 运行时驮 skill 自带的两个脚本（render 渲染 + validate 校验）。
- **语言不统一是刻意的 KISS 取舍**：Node 运行时为 validate-course.mjs 反正甩不掉，render.mjs 搭便车零成本；移植 Python 省不掉 Node（validate 还在）却要多写一份 + 扛移植回归风险，净亏。站长权衡后拍板不移植。

### 对既有 ticket 的影响

- **06 技术栈选型**：其第 1 条尾句「08 渲染器的语言与此同栈（Python）」被本 ticket 更正为 **Node**，已在 06 末尾留更新注记。服务从「纯 Python」修正为「Python 主栈 + Node 运行时」。
- **05 改造点盘点**：其「MD→HTML 渲染器不存在、需自建管线」的判断，被探查更正为「渲染器以 render.mjs 形式存在于 workspace，自建 = 采用它」——结论方向不变（仍需把渲染显式纳入服务），但成本量级大幅下修。

### 立题里那句输入假设的更正

Question 末尾「若选自建渲染器，语言即 Python」是 06 关闭时带进来的假设，已被 Q4 推翻——理由见上。
