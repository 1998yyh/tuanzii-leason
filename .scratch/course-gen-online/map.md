# 在线课程生成 Workflow —— Wayfinder 地图

## Destination

一份**锁定的实施方案 spec**：把 teach-yourself-skill 改造为独立的在线课程生成服务（站长本人专用触发 + 双轨过程展示），生成产物经现有 build.py 净化链路上架到静态门户。spec 落定前不动手写实现。

## Notes

**领域术语（已敲定）：**

- **生成服务**：独立部署的创作者侧后端，驱动 teach-yourself-skill 跑完整课程生产流程。
- **诞生记**：访客可见的脱敏生产时间线，事后渲染为静态页面随课程一起部署。绝不暴露 workspace 内部资料、prompt、来源细节——skill 的披露边界规则对访客侧继续成立。
- **双轨展示**：创作者看全部（workspace 演进、质检报告、agent 思考流）；访客只看脱敏版诞生记。
- **中途提问**：agent 生成中缺信息时挂起，等站长在网页回答后恢复。**硬需求**——驱动方案必须支持会话挂起/恢复/注入输入。
- **双模式闸门**：全自动跑完 vs 逐批次（3-4 章）人工验收，站长开课前二选一。同样依赖挂起/恢复。

**每个会话应查阅的资料：**

- teach-yourself-skill 本体：`~/.agents/skills/teach-yourself-skill/SKILL.md` 及其 references/、templates/、scripts/
- 项目 `CLAUDE.md`：净化链路（build.py → dist/ → deploy.sh）与零依赖红线
- 现有课程实例：`courses/rag/`（16 章成品，workspace/ 有真实生成痕迹）

**长期偏好：**

- 零依赖红线只约束门户；生成服务可以自由选型但保持 KISS。
- 发布决定权永远在站长手里；全自动不等于自动上架。
- 禁止 git 提交/分支操作，除非用户主动要求。

## Decisions so far

- [终点与系统边界](issues/01-destination-and-scope.md) —— 终点=实施方案 spec；仅站长自用；双轨展示；独立服务 + 产物上架现有门户
- [交互模式决策](issues/02-interaction-modes.md) —— 简易输入+中途提问；双模式闸门；实时流式+事后静态回放；CVM 同机新端口
- [Research: Claude Agent SDK 能力边界](issues/03-research-agent-sdk-capabilities.md) —— SDK 能扛：本地 skill 可加载；include_partial_messages 流出 thinking/工具/增量文本；canUseTool 回调无限期挂起等网页回答、defer+session_id resume 跨进程批次验收、interrupt 可打断；Python 与 TS 核心对等，research 建议 Python（ClaudeSDKClient 贴合常驻服务）；**关键风险：订阅 OAuth 被 2026-02 条款字面禁止用于 Agent SDK，须上 API key**
- [Research: 单课生成成本与时长估算](issues/04-research-cost-and-duration.md) —— 单课 ≈$15-40（¥110-290）/ 无人值守 4-8 小时；成本不是瓶颈时长才是；MVP 单进程 async 够用，章节不可并行，批次 checkpoint 续跑
- [Research: teach-yourself-skill 在线化改造点盘点](issues/05-research-skill-adaptation-points.md) —— validate-course.mjs 可直接黑盒调用；**MD→HTML 渲染器不存在**（HTML 是 agent 手写，需自建管线）；HITL 假设点 11 处；发布形态=物理剥离 workspace；建议 vendor skill 进服务仓库

## Not yet specified

- 访客侧「诞生记」页面的信息架构与内容筛选规则（哪些 workspace 信号允许进脱敏版）——05 已给出披露边界清单，待做产品设计决策
- 生成服务与 build.py / deploy.sh 的集成方式（产物落盘后手动跑还是服务触发）——05 已确认 build.py 可作为发布闸门后的确定性一步，待决策
- 服务自身的测试与质量策略（validate-course.test.mjs 可作部署冒烟自检）
- 诞生记的视觉风格（是否延伸门户 Guardnet 暗黑风）

## Out of scope

- 多用户系统：注册、配额、计费（仅站长自用，已确认）
- 访客实时直播生成过程（访客只看事后静态诞生记，已确认）
- 门户功能改动（除新增诞生记静态页的入口链接）
- 课程内容的人工编写/润色流程改动（skill 的内容质量规则原样保留）
