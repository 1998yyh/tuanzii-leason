# 渲染管线决策：自建渲染器 vs Agent 直写 HTML

Type: grilling

## Question

05 调研发现：teach-yourself-skill 声称「HTML 由 Markdown 渲染生成」，但仓库里**根本没有渲染脚本**——example 课的 HTML 是 agent 按 assets/ 的 shell 约定逐章手写的（wiki 术语 → tooltip span、mermaid 块 → figure 卡片、注入章节导航/目录/页脚，这些转换规则只存在于 agent 的隐式行为里）。

在线化服务必须二选一（或混合）：

1. **自建确定性渲染器**：反向工程 example 的转换规则，写成脚本（Node/Python）。好处：渲染结果可复现、风格全课统一、agent 只管写 Markdown 更省 token；坏处：一次性开发工作量，规则要跟随课程模板演进。
2. **Agent 直写 HTML**：维持现状，agent 每章写 md + 手写 HTML，validate-course.mjs 做结构回归。好处：零前期开发；坏处：每章多烧一份输出 token、风格一致性靠 agent 自觉、phase-1 只能查结构查不出风格漂移。
3. **混合**：渲染器管骨架（导航/目录/页脚/卡片包装），正文内容块由 agent 写 HTML 片段嵌入。

注意与 06（技术栈选型）联动：若自建渲染器，用哪门语言写跟服务技术栈同决策。
