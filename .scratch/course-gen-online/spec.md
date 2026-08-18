# 在线课程生成服务 —— 实施方案 Spec

Type: spec
Status: ready-for-agent
Source: [Wayfinder 地图](map.md) + 11 张决策 ticket（01–11）收敛
Date: 2026-08-18

> 本 spec 由 tuanzii:to-spec 从 course-gen-online 地图综合而来，不产代码。
> 领域术语沿用地图 Notes 的已敲定定义；红线沿用项目 CLAUDE.md。
> 下一步：tuanzii:to-tickets 拆成 tracer-bullet ticket。

---

## 问题陈述

站长目前生产一门课，要在本地 Mac 上开一整段 Claude Code 会话，全程盯着 teach-yourself-skill 跑完规划、写作、质检、发布的每一步——任务定义、来源批准、蓝图批准、标杆章校准、批次验收、披露扫描、发布闸门等十余个人工在场点，深度嵌在流程主干里。这意味着：

- **必须守在机器前**：agent 每跑到一个需要人拍板的环节就停住，等站长本地回答；一门 16 章课墙钟约两天，人被钉在会话里。
- **发布链路是危险的手工活**：产物落 `courses/<slug>/` 后要本地跑 `build.py`，再跑动生产服务器、需密码、带 `rsync --delete` 的 `deploy.sh`——一个跨机推送的高风险动作，且和「服务未来要在 CVM 同机跑」的拓扑对不齐。
- **过程不可回看、不可远程触发**：想在手机上开一门课、或离开工位后查看生成进度，都做不到。

站长想要的是：**填个主题就能远程开课，agent 缺信息时在网页上问我、我答完它继续跑，跑完在网页上一键发布，课立刻对访客可见**——把「守在本地会话里」变成「一个公网可访问、登录鉴权的常驻服务」。

## 解决方案

在现有腾讯云 CVM 上新增一个**生成服务**（独立部署的创作者侧后端，与门户同机、独立新端口、systemd 常驻），由它用 **Claude Agent SDK（Python）** 驱动 teach-yourself-skill 跑完整课程生产流程。站长通过公网 Web UI（Nginx 反代、复用 tuanzi-server-base 的 JWT 登录鉴权）：

1. **开课**：填主题 + 选闸门模式（全自动 / 逐批验收），提交即在 CVM 上起一个长任务。
2. **单轨过程展示**：生成过程**只有站长一人可见**——实时事件流（思考摘要 / 工具调用 / 增量正文 / 质检跑分）+ 顶部章节泳道全局态势 + 右侧质检面板与中途提问框。**访客侧不展示任何生产过程**，门户对访客只呈现已发布成品课程。
3. **中途提问**：agent 缺信息时挂起，把结构化问题推到网页，站长答完后 agent 恢复继续（硬需求，驱动方案必须支持会话挂起/恢复/注入）。
4. **发布**：产物经 vendored `render.mjs`（md→HTML）→ `validate-course.mjs`（结构硬卡）→ 发布闸门 agent 语境披露扫描后，站长在网页点「发布」，触发 **CVM 单一发布口** 发布原语——本地跑 `build.py` + 本地拷 `dist/` 进 web 根 + 生成课自动 `git commit && push` 回 `origin`——课立刻对访客可见。

**产物经现有 build.py 净化链路上架，门户零依赖红线不动，build.py 一行不改。**

## 用户故事

### A. 开课与任务定义

1. 作为站长，我想在公网网页上填一个课程主题就开跑，以便不必守在本地 Claude Code 会话里生产课程。
2. 作为站长，我想在开课表单里选择「全自动」或「逐批次（3-4 章）验收」两种闸门模式，以便按当前精力决定要不要逐批把关。
3. 作为站长，我想在开课时填写受众、课程目标、时长、字符阈值、交付格式、发布权限、停止条件等任务定义要素，以便 agent 据此生成 MISSION.md 与 COURSE-GENERATION-SPEC.md 草案。
4. 作为站长，我想让 agent 把我填的表单收敛成任务定义草案后回显给我确认/在线编辑，以便开跑前就锁定方向。

### B. 中途提问（挂起/恢复）

5. 作为站长，当 agent 生成中缺少信息时，我想让它挂起并把结构化问题（1-4 题、每题 2-4 选项或自由文本）推到我的网页，以便我远程回答而不是让它擅自假设。
6. 作为站长，我想在网页上回答挂起的问题后 agent 从原会话无缝继续，以便中途交互不丢失上下文。
7. 作为站长，当某个批次要挂起几小时等我审核时，我想让服务进程可以退出、待我回来后从持久化会话恢复，以便长等待不占用一个常驻活进程。
8. 作为站长，我想在 agent 挂起等我时收到一个外部通知（可选），以便我不必一直盯着网页。

### C. 单轨过程展示（仅创作者可见）

9. 作为站长，我想实时看到当前章节的 agent 思考摘要、工具调用、增量正文，以便盯住一个正在干活的 agent 的即时状态。
10. 作为站长，我想在页面顶部看到一条章节泳道（每章阶段进度点阵），以便一眼看出全局跑到第几章、哪章卡住。
11. 作为站长，我想在右侧常驻面板看到当前批次的 phase-1 error/warning 计数与 phase-2 六维等级，以便随时掌握质检态势。
12. 作为站长，我想按「思考 / 工具 / 质检 / 正文」过滤事件时间线，以便在信息密集时聚焦我关心的一类信号。
13. 作为站长，我想在生成完成后仍能回看这次生成的事件时间线（静态回放），以便事后复盘。
14. 作为访客，我在门户上只应看到已发布的成品课程，看不到任何「制作中」状态或「诞生记」花絮，以便门户对访客保持极简。

### D. 批次验收（逐批模式）

15. 作为站长，在逐批模式下，我想在每批（3-4 章）完成后收到通知并看到批次报告（各阶段质检结果 + 章节预览 + 未决项衔接约束），以便决定放行下一批还是打回。
16. 作为站长，我想在批次验收页对某批打回并附评语，以便 agent 带着我的反馈重做该批。
17. 作为站长，我想让我的批次评语被写入 NOTES.md / learning-records，以便下一批生成能读到并延续。

### E. 渲染与校验

18. 作为站长，我想让 agent 只写 Markdown、由服务侧确定性渲染器产出 HTML，以便 agent 专注内容质量、渲染风格全课统一可复现。
19. 作为站长，我想让每章渲染产物必须通过 `validate-course.mjs` 结构校验才能进批次验收/发布闸门，以便结构回归硬卡不放过。
20. 作为站长，当渲染产物校验失败（退出码 1）时，我想让服务把该批打回返工而不是放行，以便坏结构不进成品。

### F. 发布闸门与披露卫生

21. 作为站长，我想在发布前让服务对所有学生可见文件跑一次披露扫描（脚本硬规则 + agent 语境复核），以便成品正文不出现「内部资料/你提供/样章/rubric/质检/生成过程」等黑话与内部字段/私有路径。
22. 作为站长，我想在发布闸门页看到整课回归报告 + 披露扫描命中项，并逐条裁决（改/删/豁免留证），以便发布决定权始终在我手里。
23. 作为站长，我想默认使用人工发布闸门（course.json status=manual-review），只有我明确放行才发布，以便全自动生成不等于自动上架。
24. 作为站长，当同一章连续三轮仍有 blocker（或审校意见互相冲突）时，我想让服务停止自动返工并转人工介入页，以便死循环被及时打断。

### G. 发布原语（CVM 单一发布口）

25. 作为站长，我想在网页点「发布」后，由 CVM 上的服务本地跑 `build.py`，以便净化生成 courses.json + dist/（build.py 一行不改）。
26. 作为站长，我想让服务把 `dist/` 本地拷进 web 根 `/var/www/tuanzii`（同机本地拷贝，无 SSH/rsync --delete），以便发布不再是跨机推送的危险动作、且 live 站点对 build 拆建窗口免疫。
27. 作为站长，我想让服务在发布时把生成课 `git commit && push` 回 GitHub `origin`，以便生成课进 git 才算真上线（CVM 磁盘挂了有异地副本、Mac 可 `git pull` 拿到）。
28. 作为站长，我想让手写课（rag/langchain 现状）仍走「Mac 写 → push → CVM pull → 触发发布（build + 本地拷，无需再 push）」路径，以便两类课共用同一个 CVM 单一发布口、web 根只有一个写入者。
29. 作为站长，我想让发布后课立刻对访客可见，无需我再手动跑任何命令。

### H. 服务部署与鉴权

30. 作为站长，我想把服务代码并进门户 repo 的 `service/` 子目录（单 repo），以便 CVM 上一个 git clone 同时是服务工作区 + 发布源 + 课程源，一次 `git pull` 全更新。
31. 作为站长，我想让 `build.py` 把 `service/` 列进跳过清单，以便门户 dist/ 纯净度不受服务代码影响。
32. 作为站长，我想让服务以 systemd unit 常驻（开机自启、崩溃重拉、日志进 journald、EnvironmentFile 注入密钥），以便它稳定长活。
33. 作为站长，我想让服务只绑 `127.0.0.1`、由 Nginx 反代公网，以便 API key / 发布权限锁死在服务进程内、永不出网。
34. 作为站长，我想让每个受保护请求都用 PyJWT 以共享 `JWT_SECRET` 本地验签（HS256 + 验 exp + 断言 type==access），以便复用 tuanzi-server-base 的登录、不自造鉴权、无需回调 Nest。
35. 作为站长，我想让服务只认「能签出 access token 的就是我本人」（只开登录不开注册），以便验签通过即授权，不需要比对 sub。
36. 作为站长，我想让服务的 Anthropic 凭证走 `ANTHROPIC_API_KEY` 环境变量（按量计费，不进仓库），以便避开订阅 OAuth 被 2026-02 条款字面禁止用于 Agent SDK 的合规风险。

### I. 长任务稳定性

37. 作为站长，我想让一门课作为一个单进程 async 长任务运行（内部批次串行、章节不并行），以便符合伏笔链与批次质检 scope 的硬顺序依赖。
38. 作为站长，我想让任务状态（session_id / 状态 / 批次 checkpoint / 质检记录）持久化到 SQLite，以便服务重启后能扫未完成任务、凭 session_id 调 SDK resume 续跑。
39. 作为站长，我想让批次失败从批次头重跑而非整课重来（workspace/learning-records 天然是 checkpoint），以便返工代价可控。
40. 作为站长，我想让任务有超时（8-12h）与预算（max_turns / max_budget_usd）双保险，以便失控任务被兜住。

## 实现决策

已在地图 11 张 ticket 中拍板、直接进入实施的决策：

### 服务形态与技术栈
- **技术栈 = Python 主栈（FastAPI + claude-agent-sdk）+ 一个 Node ≥18 运行时**（驮 vendored `render.mjs` + `validate-course.mjs`）。语言不统一是刻意的 KISS 取舍：Node 运行时为 validate 甩不掉，render 搭便车零成本，移植 Python 净亏。（ticket 06 + 08）
- **驱动方式 = Claude Agent SDK（Python），全程用 `ClaudeSDKClient`**（不用独立 `query()`——它不支持 interrupt）。**排除** Claude Code CLI 子进程驱动与裸 Messages API 两条路线（站长明确拍板）。（ticket 03 补充）
- **进程架构 = 单进程 async**，一门课 = 一个长任务，内部批次串行。不上任务队列（站长自用、并发 1-2 课，YAGNI）。（ticket 04 + 06）
- **会话状态存储 = SQLite（标准库 sqlite3）**。任务表存 session_id / 状态 / 批次 checkpoint / 质检记录。重启恢复 = 启动扫未完成任务 → 凭 session_id 调 SDK `resume`。（ticket 06）

### SDK 能力落地（均有官方一手机制，见 ticket 03）
- **skill 加载**：vendored skill 进 `service/`，用 `plugins=[{"type":"local","path":...}]`（路径 B）或 `setting_sources` + `skills=["teach-yourself-skill"]`。会话 init 的 SystemMessage 断言 skill 已加载。
- **流式事件**：`include_partial_messages=True` 吐 StreamEvent（增量文本/工具入参增量）；`AssistantMessage` 的 block 分类捕获 ThinkingBlock/ToolUseBlock/TextBlock；thinking 文本须配 `thinking={"type":"adaptive","display":"summarized"}`（Opus 4.7+ 默认只给签名）。
- **中途提问（挂起/注入）= AskUserQuestion 工具 + `can_use_tool` 回调**：回调可无限期挂起，`PermissionResultAllow(updated_input=...)` 注入答案后恢复。
- **长等待批次验收 = `defer` 决策 + `resume=session_id`**：进程可退出，审完后从持久化会话恢复。
- **约束 skill 在主线程跑生成主流程**：子 agent 无 token 级流式增量、也不支持 AskUserQuestion，重派生会让「过程可见」和「中途提问」降档。

### 渲染与校验管线（ticket 08 + 05）
- **渲染 = 采用 skill workspace 现成的 `render.mjs`（零依赖 Node ESM，约 216 行），不从零反向工程、不移植 Python**。agent 只写 md、脚本产 HTML。
- **vendor delta**：render.mjs 输出比成品少一行 `<script src="../assets/course.js" defer></script>`，vendor 时补上这行补丁。
- **`render.mjs` 与 `validate-course.mjs` 一起 vendor** 进 `service/`、记上游 commit hash / 日期（沿用 humanizer-dependency.md 的版本记录约定）。
- **validate-course.mjs 当强契约黑盒消费**：命令 `node validate-course.mjs <course-root> [--config] [--output-dir] [--no-write]`；退出码 **0**=通过（含 warning）/**1**=有 error（reject）/**2**=运行错误；产 `quality/phase-1-*.{json,md}`；报告含 sha256 `contentHash`（phase-2 报告的绑定凭据，哈希不一致 phase-2 失效）。vendor 后加 wrapper 固定接口，上游同步须跑 `validate-course.test.mjs` 回归。
- **渲染时机 = 生成服务侧（生成时渲染）**，build.py 不碰渲染——它只净化拷贝成品 HTML。

### 发布原语（ticket 10）
- **核心不变量：web 根 `/var/www/tuanzii` 只有 CVM 一个写入者**，git（GitHub `origin`）是两机对账唯一底座。
- **发布原语（闸门放行后）**：CVM 本地跑 `python3 build.py` → `dist/` 本地拷进 web 根（独立目录，live 站点对 build 拆建窗口免疫）→ 生成课 `git commit && push` 回 `origin`（方案 X）。
- **deploy.sh 整个退休**，三件活拆解：装 Nginx/放行/注释默认 server → 一次性 bootstrap（与「每次发课」解耦）；`build.py` → 服务 CVM 本地调；`rsync --delete` 跨机推送 → 同机本地拷贝。**顺手拆掉 rsync --delete 暗雷**（单一写入者后不存在第二写入者）。
- **CVM 持一个限定到本 repo 的 GitHub token**（用于方案 X 的 push；获取与注入细节属实现期）。

### 服务部署与鉴权（ticket 11）
- **仓库拓扑 = 单 repo**：`service/` 子目录，build.py 跳过清单 +1。vendored skill（含 render/validate）落在 `service/` 下。
- **常驻 = systemd unit**：venv 装 Python 依赖（不碰系统 Python）；两个 EnvironmentFile 关键项 `ANTHROPIC_API_KEY` + `JWT_SECRET`。淘汰 docker/nohup。
- **暴露鉴权 = Nginx 反代公网 + 服务绑 127.0.0.1 + PyJWT 本地验签**。判定逻辑（与 tuanzi-server-base `src/auth/jwt.strategy.ts` 逐字对齐）：
  ```
  verify_access_token(token):
    payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])   # 验签 + 默认 ignoreExpiration:false 即验 exp
    assert payload["type"] == "access"                              # 挡 refresh token 冒充
    return payload["sub"]                                           # 单用户，sub 无需比对；验签过即授权
  # 任一步失败 → 401
  ```
  payload 形状 `{ sub, type }`；access TTL 7200s、refresh 604800s；登录/续期走 tuanzi-server-base 现成 `POST /auth/login`、`POST /auth/refresh`。**共享同一个 `JWT_SECRET`** 是本地验签成立的前提。
- **腾讯云安全组人工放行**：UI 若走独立公网端口，需人去控制台放行入站 TCP（同门户 9000 老规矩）。

### 过程页信息架构（ticket 09 + 07）
- **实时过程页 = 变体 B（单流事件时间线 + 右侧质检面板/提问框）+ 顶部 C 章节泳道**混搭。展示信号集严格受 03 事件模型约束。
- **访客侧生产过程展示（诞生记）整个砍掉**：脱敏投影层、变体 A、05 的三层披露过滤（诞生记用途）全部作废。
- **成品正文披露卫生保留**：validate-course.mjs 硬规则 + 发布闸门 agent 语境扫描继续把关（这是成品质量卫生，与「向访客展示 workspace」是两回事）。
- **UI 落地参照 = 07 原型** `.scratch/course-gen-online/prototype/creator-ui-prototype.html`（Guardnet 暗黑风：`#000` 底 + `#8fb1ff` 冰蓝 accent，四屏全流程）。

## 测试决策

**好测试的标准**：只测外部可观察行为，不测实现细节；优先复用最高层 seam；用真实课程数据当 fixture（`courses/rag/` 是 16 章成品，天然 fixture）。整个服务收敛到**三个互不重叠的 seam**，各锁一个高风险面：

### Seam 1（主）—— 发布原语纯函数核
- **测什么**：`publish(slug)` 这条链路（build.py → 本地拷进 web 根 → git commit+push）做成**依赖可注入、不碰真实生产**的函数。输入一个已落盘的 `courses/<slug>/`，断言「web 根已更新到最新 dist + git 提交已生成」。
- **怎么测**：web 根用临时目录、git remote 用本地裸仓（`git init --bare`）stub，`courses/rag/` 当真实 fixture。断言：build 产物落到临时 web 根、提交 SHA 存在于裸仓、幂等重跑不炸。
- **为什么**：它动 web 根、动 git，是整个服务回归风险最高的面。

### Seam 2（复用，不新建）—— validate-course.mjs 既有契约
- **测什么**：服务**不重测** validate 本身（它自带 `validate-course.test.mjs` 4 用例）。只在集成层断言「服务把渲染产物喂给 validate、按退出码 0/1/2 正确分流」（0/warning→放行、1→打回返工、2→报运行错误）。
- **怎么测**：vendor 时跑 validate 自己的 `node --test validate-course.test.mjs` 做回归；服务侧用一个已知合法课程 + 一个已知坏结构课程，断言分流决策。
- **为什么**：validate 是强契约（规则 ID/退出码/报告 schema 是流水线消费点），当黑盒锁契约即可，重测等于测上游。

### Seam 3 —— JWT 本地验签判定函数
- **测什么**：`verify_access_token(token) -> sub | 401` 纯函数。
- **怎么测**：用共享 `JWT_SECRET` 现签测试 token，断言四类：合法 access 放行且返回 sub / 过期 token 401 / refresh token（type 非 access）401 / 签名错 401。不碰 Nest、不碰网络。
- **为什么**：它挡住的是「能烧钱、持 API key、能改 web 根」的高价值目标，鉴权回归必须有护栏。

### 刻意不测（附理由）
- **SDK 会话状态机（挂起/恢复/注入）**：对 SDK 的薄封装，测它等于测 Anthropic 的库。
- **渲染器 render.mjs**：skill 上游资产，vendor 时按 08 的「输出与成品近字节一致」做一次性快照核对，不进服务测试套。
- **实时事件流 UI**：纯展示层，03 已界定信号集，无业务逻辑可锁。
- 先行参照：`~/.agents/skills/teach-yourself-skill/scripts/validate-course.test.mjs`（node:test，合法课程通过 / 五类硬失败规则 ID 断言 / 报告落盘 / contentHash 变化）是本服务测试风格的同类范本。

## 范围之外

- **访客侧生产过程展示（诞生记）**：脱敏时间线花絮页、三层披露投影层、07 变体 A 双轨并置——2026-08-18 砍掉，门户对访客只呈现已发布成品课程。（注意区分：成品**正文**披露卫生仍在范围内）
- **多用户系统**：注册、配额、计费。仅站长自用，验签通过即授权，不比对 sub。
- **门户功能改动**：门户对访客只多一个已发布成品课程入口，无任何生产过程相关改动；portal.js/portal.css 不动。
- **课程内容质量规则改动**：teach-yourself-skill 的内容质量规则、humanizer 五维评分、rubric 原样保留，本 spec 不改 skill 的教学逻辑。
- **render.mjs 移植 Python**：明确不做，Node 运行时反正甩不掉。
- **任务队列 / 多课并发 worker**：YAGNI，单进程 async 够用；多用户才需要。
- **课程内章节并行**：伏笔链 + 批次质检 scope 是硬顺序依赖，明确不并行。
- **订阅 OAuth 凭证路径**：合规风险，明确不用，锁定 API key。
- **build.py / courses.json / dist/ 的任何手改**：build.py 一行不改（服务是调它不是绕过）；courses.json/dist/ 禁手改红线不碰。

## 补充说明

### 实现期细节（写实施时落地，不单开决策 ticket）
- 服务自身的测试与质量策略：`validate-course.test.mjs` 可作部署冒烟自检。
- 一次性 bootstrap 脚本形态（从 deploy.sh 劈出的装 Nginx/放行 firewalld·SELinux/注释默认 80 server 那段，带 `tuanzii-default-server-disabled` 标记）。
- CVM GitHub token 的具体获取与注入方式（方案 X push 用，限定到本 repo）。
- 发布闸门屏最终文案与预览入口。
- Nginx 新增 server/location 反代形态、UI 公网端口取值。

### 红线对齐清单（施工时逐条守住，来自 CLAUDE.md）
- build.py 一行不改；courses.json / dist/ 禁手改；deploy.env / dist/ 禁提交。
- 门户零依赖红线只约束门户；生成服务可自由选型但保持 KISS。
- 发布决定权永远在站长手里；全自动 ≠ 自动上架。
- 禁止 git 提交/分支操作，除非站长主动要求（方案 X 的自动 push 是站长已拍板的例外，且只在发布原语内、只 push 生成课）。
- 中文注释贯穿全项目，新代码保持一致。

### 关键风险（来自 research）
- **最大风险是凭证合规不是技术**：订阅 OAuth 被 2026-02 消费者条款字面禁止用于 Agent SDK，架构上把凭证做成可替换环境变量（已定 API key）。
- thinking 文本 Opus 4.7+ 默认只给签名，须显式 `display:"summarized"`。
- 子 agent 无 token 级流式、不支持 AskUserQuestion——约束 skill 主线程跑主流程。
- Python `query()` 不支持 interrupt——全程 `ClaudeSDKClient`。

### 已核实的代码库现状（2026-08-18）
- 门户 repo `origin` = `https://github.com/1998yyh/tuanzii-leason.git`（方案 X push 目标真实存在），当前分支 main。
- `courses/rag/`、`courses/langchain-langgraph/` 双课在；`courses/rag/workspace/scripts/render.mjs`（8237B）存在。
- `~/.agents/skills/teach-yourself-skill/scripts/` 下 `validate-course.mjs`（22698B）+ `validate-course.test.mjs`（3888B）存在（走 ~/.agents 真实路径，~/.claude 是符号链接）。
- `build.py:39-55` 坏课跳过逻辑在；`deploy.sh:90` 确实内跑 build.py（印证 ticket 10「形态 2 冗余」）。
- `tuanzi-server-base` 在 `/Users/hao.yang/Desktop/AI/tuanzi-server-base`（JWT 复用有源可查）。
