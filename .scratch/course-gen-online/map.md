# 在线课程生成 Workflow —— Wayfinder 地图

## Destination

一份**锁定的实施方案 spec**：把 teach-yourself-skill 改造为独立的在线课程生成服务（站长本人专用触发 + **单轨过程展示，仅创作者可见**），生成产物经现有 build.py 净化链路上架到静态门户。spec 落定前不动手写实现。

## Notes

**领域术语（已敲定）：**

- **生成服务**：独立部署的创作者侧后端，驱动 teach-yourself-skill 跑完整课程生产流程。
- **单轨过程展示**：生成过程只有站长（创作者）一人可见——实时流式 + 批次质检 + 中途提问。访客侧**不展示任何生产过程**，门户对访客只呈现已发布成品课程。（原「双轨展示 / 诞生记」方案已于 2026-08-18 砍除，见 Out of scope。）
- **披露卫生（保留）**：teach-yourself-skill 对**成品课程正文**的披露边界规则继续有效——正文不得出现「内部资料 / 样章 / rubric / 质检」等黑话，由 validate-course.mjs + 发布闸门披露扫描把关。这与「向访客展示 workspace」是两回事，被砍的只有后者。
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

- [终点与系统边界](issues/01-destination-and-scope.md) —— 终点=实施方案 spec；仅站长自用；~~双轨展示~~（已被 09 改为单轨）；独立服务 + 产物上架现有门户
- [交互模式决策](issues/02-interaction-modes.md) —— 简易输入+中途提问；双模式闸门；实时流式+事后静态回放；CVM 同机新端口
- [Research: Claude Agent SDK 能力边界](issues/03-research-agent-sdk-capabilities.md) —— SDK 能扛：本地 skill 可加载；include_partial_messages 流出 thinking/工具/增量文本；canUseTool 回调无限期挂起等网页回答、defer+session_id resume 跨进程批次验收、interrupt 可打断；Python 与 TS 核心对等，research 建议 Python（ClaudeSDKClient 贴合常驻服务）；**关键风险：订阅 OAuth 被 2026-02 条款字面禁止用于 Agent SDK，须上 API key**
- [Research: 单课生成成本与时长估算](issues/04-research-cost-and-duration.md) —— 单课 ≈$15-40（¥110-290）/ 无人值守 4-8 小时；成本不是瓶颈时长才是；MVP 单进程 async 够用，章节不可并行，批次 checkpoint 续跑
- [Research: teach-yourself-skill 在线化改造点盘点](issues/05-research-skill-adaptation-points.md) —— validate-course.mjs 可直接黑盒调用；**MD→HTML 渲染器不存在**（HTML 是 agent 手写，需自建管线）；HITL 假设点 11 处；发布形态=物理剥离 workspace；建议 vendor skill 进服务仓库
- [技术栈与驱动架构选型](issues/06-grilling-tech-stack-architecture.md) —— Python(FastAPI + claude-agent-sdk) + 单进程 async + SQLite 状态库 + API key 凭证 + vendor skill 记上游 hash；渲染器语言随服务同栈
- [Prototype: 创作者侧 Web UI 原型](issues/07-prototype-creator-ui.md) —— 产出可点单文件 [creator-ui-prototype.html](prototype/creator-ui-prototype.html)（零依赖 Guardnet 暗黑风，四屏全流程）；形态收敛的三屏（开课表单/批次验收/发布闸门）各一版，形态最开放的**实时过程页做了 3 个结构性变体**（A 双轨并置 / B 单流+质检抽屉 / C 章节泳道+焦点，信号受 03 事件模型约束）；选型/混搭是站长看完原型后的决定，毕业成过程页 IA ticket
- [实时过程页信息架构定稿 + 访客侧收窄](issues/09-process-page-ia-and-visitor-cut.md) —— **访客侧过程展示整个砍掉（双轨→单轨）**，诞生记脱敏层与变体 A 作废，但成品正文披露卫生保留；**实时过程页锁定 = 变体 B（单流+质检抽屉）+ 顶部 C 章节泳道**混搭，展示信号集不变
- [渲染管线决策](issues/08-grilling-rendering-pipeline.md) —— 采用 skill workspace 里现成的零依赖 Node 渲染器 `render.mjs`（agent 只写 md、脚本产 HTML；生成时渲染、build.py 不动、产物过 validate-course.mjs 硬卡）；**不移植 Python**，与 validate 共用一个 Node 运行时——**服务修正为 Python 主栈 + Node 运行时**（推翻 06「渲染器同栈 Python」子决策）
- [生成服务与 build/deploy 的集成方式](issues/10-grilling-build-deploy-integration.md) —— **换发布方式、deploy.sh 整个退休**：拓扑戳破（服务在 CVM 同机、deploy.sh 是本地→远程推送工具、git 源真相在 Mac）→ 定「**CVM 单一发布口**」：web 根只有 CVM 一个写入者，git 当两机对账底座；发布原语=CVM 本地跑 build.py + 本地拷 dist/ 进 web 根 + **生成课自动 git push 回 origin（方案 X）**；deploy.sh 三件活拆成「一次性 bootstrap + 服务调 build.py + 同机本地拷贝」；顺手拆掉 rsync --delete 暗雷
- [服务自身部署形态](issues/11-grilling-service-deployment.md) —— **单 repo**（服务并进门户 repo 的 `service/`，build.py 跳过它）+ **systemd** 常驻 + **Nginx 反代公网 + 复用 tuanzi-server-base 的 JWT 本地验签**（HS256/`JWT_SECRET` 共享/PyJWT `jwt.decode` 无需回调 Nest；payload `{sub,type}`，校验「验签+未过期+type==access」；只开登录不开注册→验签过即站长授权）；API key/发布权限锁死服务内部，服务绑 127.0.0.1

## Not yet specified

- 服务自身的测试与质量策略（validate-course.test.mjs 可作部署冒烟自检）——偏实现期细节，MVP 阶段 spec 带一句即可，暂不单开 ticket
- 一次性 bootstrap 脚本形态（从 deploy.sh 劈出的装 Nginx/放行/注释默认 server 那段）、CVM GitHub token 的具体获取与注入、发布闸门屏最终文案与预览入口——均为实现期细节，写 spec 时落地，不单开 ticket

> **frontier 已清空 → 地图完成。** 通往终点（锁定的实施方案 spec）的路已无剩余决策 ticket：技术栈、驱动架构、渲染管线、产物集成、服务部署、鉴权全部落定。剩下的全是实现期细节（见 Not yet specified），不含待决策项。**下一步：交棒写实施 spec（`spec.md`），本地图的规划使命完成。**

## Out of scope

- **访客侧生产过程展示（诞生记）**：脱敏时间线花絮页、三层披露投影层、07 变体 A 双轨并置——2026-08-18 站长决定整个砍掉，门户对访客只呈现已发布成品课程（09 定界）。注意与保留项区分：成品**正文**的披露卫生仍在范围内
- 多用户系统：注册、配额、计费（仅站长自用，已确认）
- 门户功能改动（门户对访客只多一个已发布成品课程的入口，无生产过程相关改动）
- 课程内容的人工编写/润色流程改动（skill 的内容质量规则原样保留）
