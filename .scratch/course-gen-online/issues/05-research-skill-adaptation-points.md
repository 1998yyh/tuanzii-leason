# Research: teach-yourself-skill 在线化改造点盘点

Type: research
Status: resolved

## Question

把 teach-yourself-skill 的全部文件（SKILL.md、references/ 七份、templates/ 六份、scripts/、examples/）读穿，盘点在线化需要动的地方。输出四份清单：

1. **确定性脚本清单**：哪些可以被生成服务直接调用（validate-course.mjs、build.py 等），输入输出契约是什么。
2. **HITL 假设点清单**：skill 里哪些环节假设本地人工在场（任务定义确认、批次验收、发布闸门、披露扫描、人工发布审核），每个环节在线化后对应什么网页交互。
3. **披露边界规则清单**：workspace 里哪些内容类型绝不能进访客可见的诞生记，哪些可以脱敏后展示——这是脱敏层的设计输入。
4. **skill 文件处理策略**：生成服务是原样引用 `~/.agents/skills/teach-yourself-skill/`（跟随本地更新），还是 fork 一份进服务仓库（可控但会漂移）？给出利弊分析和建议。

## Answer

以下行号均指 `/Users/hao.yang/.agents/skills/teach-yourself-skill/` 下的文件（注意走 `~/.agents` 真实路径，`~/.claude` 是符号链接）。

### 1. 确定性脚本清单

**1.1 `scripts/validate-course.mjs` —— 仓库内唯一真正的确定性脚本，可当黑盒直接调用**

- 命令：`node <skill-root>/scripts/validate-course.mjs <course-root> [--config <file>] [--output-dir <dir>] [--no-write]`（validate-course.mjs:574-588）
- 输入：课程根目录。默认要求 `workspace/MISSION.md`、`workspace/RESOURCES.md`、`workspace/COURSE-GENERATION-SPEC.md`、`workspace/COURSE-BLUEPRINT.md`、`workspace/NOTES.md`、`lessons` 六个必需路径（L17-30 `DEFAULT_CONFIG`）；扫描 `index.html / course.json / lessons / reference / markdown / assets` 六个内容根；自动读取 `<course-root>/.teach-yourself-qc.json` 覆盖默认配置（L74-108 `loadConfig`），覆盖项为 `requiredPaths / contentRoots / forbiddenMermaidTypes / allowedExternalUrlPrefixes / unregisteredExternalUrlSeverity`
- 输出：
  - 文件：`quality/phase-1-deterministic.json` + `quality/phase-1-deterministic.md`（L537-542；`--no-write` / `--output-dir` 可改）
  - stdout：逐条 issue（含稳定规则 ID + 文件 + 行号）+ 汇总行（L598-607）
  - 退出码：**0** = 通过（允许 warning，decision 为 `phase1_passed` / `phase1_passed_with_warnings`）；**1** = 有 error（decision `reject`）；**2** = 参数或运行错误（L608-612）
  - 报告含 `contentHash`（sha256，L497-510）——是 phase-2 报告的输入凭据，哈希不一致 phase-2 立即失效（SKILL.md:395）
- 前置条件：Node ≥ 18（ESM + node:test）；零 npm 依赖，只用 node: 内置模块（L3-13）；不访问网络、不执行课程代码（L529-534 `limitations`）
- 豁免机制：文件内注释 `qc-ignore RULE_ID` 或 `qc-ignore *`（L127-129），SKILL.md:438 要求例外必须人工审核
- 检查项全集：必需路径、Markdown 围栏闭合、HTML 必备元素/doctype/lang/重复 id、本地链接与锚点、Mermaid 图类型声明与禁用类型、外链是否登记进 RESOURCES.md/course.json/白名单、占位符、内部字段、本机私有路径、course.json 合法性/章节编号/href 唯一性（L296-495）

**1.2 `scripts/validate-course.test.mjs` —— 配套自检测试**

- 命令：`node --test scripts/validate-course.test.mjs`；4 个用例：合法课程通过、五类硬失败的规则 ID 断言、报告落盘、MISSION 改动后 contentHash 变化（test.mjs:54-123）。适合服务部署后的冒烟自检，也可 `import { runValidation }` 做库调用（L266，函数级 API，支持 `writeReports: false`）。

**1.3 Markdown → HTML 渲染管线：不存在——这是重要发现**

- SKILL.md:172 写明「Markdown 是数据源，HTML 由 Markdown 渲染生成；修改时必须从 Markdown 出发重新渲染，不直接修补 HTML」，L208 也提到「渲染器」，README.md:96 批次流程含「写完 Markdown → 生成 HTML」——但整个仓库 scripts/ 下**没有任何渲染脚本**，没有 CLI、没有 npm 包、没有 generator meta 标记。
- example 的 MD/HTML 对比证明渲染不是通用 Markdown 转换器能完成的：
  - MD 的 `[[Code Review（CR）]]` wiki 语法 → HTML 的 `<span class="term" tabindex="0" data-tip="…">`（tooltip 文案来自术语表，lessons/01-why-ai-code-review.md vs .html）
  - ` ```mermaid ` → `<figure class="diagram-card"><pre class="mermaid">…</pre><figcaption>…</figcaption></figure>`
  - 表格 → `<div class="table-wrap"><table>`
  - 每页注入 chapter-nav 侧栏（整课 9 章导航）、右侧 toc（本章目录带编号）、lesson-nav（上一章/下一章）、lesson-header（时长/摘要/Markdown 源链接）、site-footer（含发布状态文案「人工审核稿」）
- 结论：HTML 是 agent 按 `assets/` 的 shell 约定逐章手写（渲染逻辑只存在于 agent 的隐式行为里）。在线化服务必须二选一：(a) 自建确定性渲染器，反向工程 example 的转换规则；(b) 让生成 agent 直写 HTML、用 validate-course.mjs 做结构回归。README.md:133-137 也允许「请按课程领域、受众……自行新增或维护模板文件」——渲染约定本来就留给具体课程。

**1.4 `humanizer-zh` —— 不是脚本，是另一个 skill 依赖**

- references/humanizer-dependency.md:3 明确「不是 Node 或 npm 依赖」；要求与 teach-yourself-skill 安装在同一 skills 根目录（L9-14）；无 CLI、无退出码契约，由 agent 读取其 SKILL.md 后执行语义改写与五维评分（SKILL.md:302-312，低于 45/50 继续修改）。缺失时仍可完成规划与 phase-1，但「中文学生可见文本不得宣称已经通过完整质量闭环」（humanizer-dependency.md:20）。在线化后服务的 agent 运行环境必须同样装好 humanizer-zh。

**1.5 门户侧 `build.py`（tuanzii-leason 本仓库）**：不属于 skill，但与发布链路衔接——skill 产出的课程目录放进 `courses/<slug>/`（含 course.json + index.html + lessons/*.html）后跑 `python3 build.py` 即被门户索引上架（CLAUDE.md「核心架构：构建净化链路」）。可作为发布闸门后的确定性一步。

### 2. HITL 假设点清单

| # | 环节 | skill 原文依据 | 在线化后的网页交互形态 |
|---|---|---|---|
| 1 | 任务定义确认（MISSION.md） | SKILL.md:20「受众、课程目标、交付格式或事实来源的缺失会显著改变产物时，先向用户确认」；L32 字符数阈值「允许用户在课程初始化时候修改」；L35 任务定义含「人工审核者、发布权限和停止条件」 | 初始化向导表单（受众/目标/时长/字符阈值/交付格式/发布权限/停止条件）→ agent 生成 MISSION.md + COURSE-GENERATION-SPEC.md 草案 → 创作者确认/在线编辑页 |
| 2 | 来源包批准 | SKILL.md:213-214「用户提供的…内部资料」「workspace 中已经批准的资源」；L230「将批准的来源与来源政策写入 RESOURCES.md」 | 来源上传/URL 提交界面 + 来源清单审批页：每条来源标可信等级、适用章节、使用限制，创作者逐条批准/拒绝后才进 RESOURCES.md |
| 3 | 蓝图批准 | README.md:83「**用户批准蓝图后再开始写作**」；SKILL.md:244 蓝图须与「用户批准样章」交叉检查 | 蓝图审阅页（章节树 + 每章主类型/教学任务/学习路径/模板组合说明），批准放行生成，打回则带评语重规划 |
| 4 | 样章（标杆章）校准 | README.md:85-92 先写 2 章标杆章，验收标准是「用户读完后说『这就是我想要的深度和节奏』」；SKILL.md:64「用户批准的标杆章用于校准」、L57、L113 样章高于通用模板 | 标杆章预览页 + 满意度确认（通过 / 打回 + 评语）；通过后固化为后续所有批次的校准基准 |
| 5 | 批次验收 | SKILL.md:282 批次须连续完成全部质检「再向用户交付」；L287「用户明确要求逐章验收时可以缩小批次」 | 批次完成通知 + 批次报告页（各阶段质检结果、章节预览、未决项衔接约束），创作者确认后开下一批 |
| 6 | phase-2 量规审校的审校者身份 | course-rubric.md:5「供审校者反复使用」、L104-112 审校步骤（「不直接在审校过程中改写原文」）；SKILL.md:188 phase-2/3 报告「由 Skill 或人工审校者写入」；L442 语义维度「必须调用 references/course-rubric.md，并保留人工抽检」 | 审校者默认是独立 agent（量规是写给执行者的操作规范），但 skill 明留人工抽检口 → 默认 agent 审校 + 创作者抽检页：展示逐维度证据/置信度，创作者可覆盖结论或要求重审 |
| 7 | 披露扫描 | SKILL.md:300「生成后对所有学生可见文件执行一次披露扫描…命中后结合语境修改，不能只做关键词删除」；脚本只覆盖硬规则三类（validate-course.mjs:422-440），关键词扫描是 agent 职责 | 发布前自动跑脚本 + agent 语义扫描，命中项列入发布审核页由创作者逐条裁决（改/删/豁免留证） |
| 8 | 人工发布闸门 | SKILL.md:430「默认使用人工发布闸门。只有用户或课程 spec 明确允许自动发布…才标记 ready 或执行自动发布」；README.md:158 流程终点「H[人工发布]」；example course.json:9 `status: "manual-review"` | 发布审批页（整课回归报告 + 披露扫描结果 + 发布按钮）；发布后触发 build.py + rsync 上架 |
| 9 | 连续三轮 blocker 转人工 | SKILL.md:415「连续三轮仍有 blocker，或审校意见互相冲突时，停止自动返工并转人工审核」；course-rubric.md:140；README.md:109 | 任务挂起通知 + 人工介入页：三轮报告对比、冲突点陈列，创作者选择改任务定义 / 人工改稿 / 放弃该章 |
| 10 | qc-ignore 例外审批 | SKILL.md:438「任何 qc-ignore 例外都要经过人工审核并在质量报告中解释」；validate-course.mjs:585 帮助文本 | 例外清单作为发布审核页附件，逐条展示规则 ID、文件、理由 |
| 11 | 质检反馈回注下一轮 | SKILL.md:260 逐章上下文含「上轮质检反馈」；SKILL.md:167 NOTES.md 记录「与用户的确认对话」 | 评语框随批次验收/打回提交，写入 NOTES.md 与 learning-records/ 供下一批读取 |

另注：references/教程实现逻辑参考.md 本身就是对一个旧在线教程生成系统的逆向描述，其 QC 决策函数（L150-157：硬性失败或 <0.7 reject、≥0.85 且 grounding≥0.9 auto_publish、其余 manual_review）、三种发布策略（auto/manual/hybrid，L171-174）、任务并发/超时/取消机制（L185-203）可直接作为在线化编排层的参考素材。

### 3. 披露边界规则清单（诞生记脱敏层设计输入）

依据：SKILL.md:289-300「控制学生可见信息的披露边界」+ validate-course.mjs 硬规则 + example 实证。

**3.1 绝不能进访客可见页的内容**

- 关键词类（SKILL.md:294，学生正文禁现）：「你提供的材料」「内部资料显示」「本课程基于某教程整理」「样章」「rubric 得分」「等待确认」
- 披露扫描关键词（SKILL.md:300）：`内部材料`、`你提供`、`蒸馏`、`样章`、`rubric`、`质检`、`生成过程`、本机路径、内部文件名——注意原文要求「结合语境修改，不能只做关键词删除」
- 脚本硬规则（validate-course.mjs，可直接复用为脱敏层第一道闸）：
  - `CONTENT_INTERNAL_FIELD`（L433）：`source_item_id(s)`、`generation_job_id`、`ref_id`、`item_id`、`follow_up_questions`、`QA 来源清单`
  - `CONTENT_PRIVATE_PATH`（L437）：`/Users/<name>/`、`/home/<name>/`、`C:\Users\<name>\`
  - `CONTENT_PLACEHOLDER`（L422-431）：TODO/TBD/FIXME/PLACEHOLDER、待补充/待完善/稍后补充/此处插入、lorem ipsum
- 文件类型：整个 `workspace/` 默认学生不可见（SKILL.md:139「学生不可见」、L161、L298「默认不是学生页面导航的一部分」）：
  - `MISSION.md`（受众内部标签、边界决策）
  - `RESOURCES.md`（来源可信等级、使用限制、断言↔来源映射、内部材料名）
  - `COURSE-GENERATION-SPEC.md` / `COURSE-BLUEPRINT.md`（验收目标、产物清单——L296 售卖模式下默认不展示受众标签/内部学习证据/产物清单/验收目标）
  - `NOTES.md`（与用户的确认对话、返工轮次内容、样章结论——SKILL.md:167）
  - `learning-records/`（批次生成记录、审核意见、决策日志——L168）
  - `quality/`（phase-1/2/3 报告：量规得分、审校意见、内容哈希——L186-188）
  - 来源的内部 ID、检索字段、数据结构（L228）
- **example 实证**：`examples/high-quality-ai-code-review/` 根本没有 workspace/ 目录——发布形态就是物理剥离 workspace 后的产物；其 `.teach-yourself-qc.json:2-10` 把 requiredPaths 覆盖为 `index.html, course.json, lessons, reference/glossary.{md,html}, assets/course.{css,js}`，剔除了默认六项中的全部 workspace/*（对照 validate-course.mjs:18-25）。即「剥离 workspace + 覆盖配置使校验继续通过」是 skill 已有实践，诞生记层应沿用同一思路。

**3.2 可脱敏后展示的内容（诞生记候选）**

- 批次进度与 scope 命名（SKILL.md:286，如 `03-06`）——「第 N 批完成」不泄密
- 质检阶段事实与计数：phase-1 error/warning 数、phase-2 六维度等级、「通过三阶段质检」这个事实；但具体 rubric 得分、审校意见细节属 quality/ 内部物，是否进诞生记是产品设计决策（skill 只禁止进学生正文，未约束元页面）
- 章节标题与目录结构演进：蓝图的脱敏投影（标题、章序、类型标签），剥离内部取舍理由与学习证据
- 公开来源清单：RESOURCES.md 中的公开 URL 条目，剥离可信等级/使用限制批注（example 章末「参考文献」节即公开形态，lessons/01-why-ai-code-review.md:195 起）
- 返工轮次计数（「本章返工 2 轮」）——计数不泄密，返工内容（NOTES.md 记录）不展示
- 时间戳与内容哈希（phase-1 报告字段，validate-course.mjs:515-528）

### 4. skill 文件处理策略

**方案 A：原样引用 `~/.agents/skills/teach-yourself-skill/`（跟随本地更新）**

- 利：单一事实源；上游/本地迭代即时生效；agent 运行时按需读 references 的机制与本地 Claude Code 一致
- 弊：① 部署目标是腾讯云 CVM，服务器上没有 `~/.agents` 目录，「原样引用」在生产根本不存在，部署链路里还是要拷贝；② 可复现性差——本地 skill 一改线上行为即漂移，出问题无法回滚定位；③ `~/.claude` 符号链接坑（MEMORY.md 已记录：脚本必须走 `~/.agents` 真实路径否则静默退出）；④ skill 仍在迭代（README.md:21-27 指向上游 chokcoco/teach-yourself-skill），上游变更可能打破服务依赖的契约（规则 ID、报告 schema、frontmatter 行为）

**方案 B：fork / vendor 进服务仓库（可控但漂移）**

- 利：版本 pin 住、可复现部署、变更随服务代码走 review、rsync 部署天然覆盖
- 弊：漂移——上游 rubric/humanizer 改进需手动同步；双份维护成本

**建议：方案 B（vendor），带三条纪律**

1. vendor 目录记录上游来源 + 同步时的 commit hash 或日期——humanizer-dependency.md:22 本身就要求「记录使用的版本或提交哈希」，沿用同一约定
2. 分层锁定：`scripts/validate-course.mjs` 是强契约（规则 ID、退出码、报告 schema 是服务流水线的消费点），vendor 后加 wrapper 固定接口，上游同步需跑 validate-course.test.mjs 回归；`references/`、`templates/` 是 agent 运行时按需读取的软契约（SKILL.md:81-88 每类正文「必须按需读取」对应文件），同步频率可以高
3. 同步做成显式操作（diff review 后手动合入），不自动跟随；且必须整目录拷贝——references 是运行时按需读取的，只拷 SKILL.md 会让服务的 agent 读不到写法指引和量规

### 关键发现

改造工作量最大的三个点：

1. **Markdown→HTML 渲染管线不存在，需从零建。** SKILL.md:172 声称「HTML 由 Markdown 渲染生成」，但仓库无渲染器；example 的 HTML 含大量定制转换（`[[术语]]`→tooltip span、mermaid→diagram-card 包装、表格→table-wrap、四组导航组件注入），规则只活在 agent 隐式行为里。无论自建渲染器还是让 agent 直写 HTML + validate-course.mjs 回归，都是新工程，且直接影响双轨展示（创作者页与访客「诞生记」页都要渲染）。

2. **HITL 环节多达 11 处且深度嵌入流程主干**，不是加一个「确认按钮」能解决的：任务定义、来源批准、蓝图批准、标杆章校准、批次验收、量规人工抽检、披露扫描裁决、发布闸门、三轮 blocker 转人工、qc-ignore 审批、评语回注。每个都是「agent 挂起 → 网页交互 → 状态恢复」的异步编排，需要任务状态机与等待态持久化（教程实现逻辑参考.md:185-203 的 jobs.ts 并发/超时/取消机制正是旧在线系统为此准备的参照）。

3. **披露边界靠 agent 语义判断，脚本只覆盖一半。** validate-course.mjs 只能查内部字段/私有路径/占位符三类硬规则；「内部材料、你提供、蒸馏、样章、质检、生成过程」等语境敏感词（SKILL.md:300）要求「结合语境修改」。诞生记脱敏层不能只写正则过滤器，应设计成三层：脚本粗筛（复用现有规则）+ agent 语境复核 + 白名单投影（只放行明确允许的内容类型）。example 已证明正确实践是物理剥离 workspace（连 .teach-yourself-qc.json 都覆盖掉 workspace 依赖），在线化应把「workspace 绝不进渲染输入」做成架构约束而非事后过滤。
