# Vendor 记录 —— teach-yourself-skill Node 脚本

本目录 vendor 自 teach-yourself-skill（上游非 git 仓库，版本凭据 = 文件 sha256 + 拷贝日期，
约定沿用 `references/humanizer-dependency.md` 的「记录版本或提交哈希」条款）。

| 文件 | 上游来源 | 上游 sha256 | vendor 日期 |
|---|---|---|---|
| `validate-course.mjs` | `~/.agents/skills/teach-yourself-skill/scripts/validate-course.mjs` | `42e95e49a62a65321806e4e76dd05bbcef6be34c441ba3201fbf819b66d46900` | 2026-08-18 |
| `validate-course.test.mjs` | `~/.agents/skills/teach-yourself-skill/scripts/validate-course.test.mjs` | `3464992fdd299778c4be1f4889c11db067ec07171091ccc0d5e159564f44accc` | 2026-08-18 |
| `render.mjs` | `courses/rag/workspace/scripts/render.mjs`（skill workspace 实例） | `439df1b06f903ea08e5422c3fe074ecc474ef6b5e767cd5eea7b3167492e9f2a` | 2026-08-18 |
| `skills/teach-yourself-skill/`（整目录） | `~/.agents/skills/teach-yourself-skill/`（**排除 examples/**） | 目录指纹 `85d97026e53a1d217a035e029395b9b016a814bd9f775cf7dac19f02dd80870f`（逐文件 sha256 排序汇总，排除 examples 后与上游逐字节一致） | 2026-08-18 |

> skill 目录的 `examples/`（828K 教学示例）不 vendor：skill 运行只读 SKILL.md 引用的
> references/templates/scripts/agents，examples 是给人看的教学材料。skill 无本地补丁，
> 逐字节一致；加载方式 = `SessionDriver.prepare_workspace` 把它 symlink 进课程工作区
> `cwd/.claude/skills/`，SDK 走 `setting_sources=["project"]` + `skills=["teach-yourself-skill"]`
> 发现并启用（官方 skills 文档路径，03 票实测背书）。

## 课程资产模板（`assets-template/`）

| 文件 | 来源 | sha256（前 16 位） |
|---|---|---|
| `course.css` / `course.js` / `mermaid.min.js` | `courses/rag/assets/`（15+ 课验证过的共用资产） | `b4c4d7eb…` / `ced3f816…` / `74d7c46d…` |

渲染产物（render.mjs）固定引用 `assets/` 三件套，生成工作区从零开始必须预置——
20 号票实弹十连拒的教训（LINK_TARGET_MISSING ×10，agent 重写内容治不了环境缺资产）。
`prepare_workspace` 拷贝进每个课程工作区；同步上游时重算 sha256 并快照核对一次。

## vendor delta（本地补丁，同步上游时须重新套用）

`render.mjs` 的 `pageTemplate` 尾部补了一行 `<script src="../assets/course.js" defer></script>`
（课时页固定两件套的第二件，见仓库 CLAUDE.md「编码规范」）。上游渲染输出缺这一行，
成品课时 HTML 必须带，故 vendor 时补上。除此行外与上游逐字节一致。

## 强契约（服务消费点）

- `node validate-course.mjs <course-root> [--config <file>] [--output-dir <dir>] [--no-write]`
- 退出码：**0** = 通过（含 warning）/ **1** = 有 error（打回）/ **2** = 运行错误
- 产 `quality/phase-1-deterministic.{json,md}`，报告含 `contentHash`（phase-2 六维质检的
  绑定凭据：内容变则哈希变，哈希不一致则 phase-2 失效，须重跑）
- `node render.mjs <courseRoot>`：读 course.json，渲染 `lessons/*.md`、`reference/*.md`
  为 HTML 并重写 `index.html`（**会覆写目标目录里的同名 HTML**，只对生成课目录跑）

## 上游同步流程

从上游重拷脚本前，先跑 `node --test validate-course.test.mjs`（在本目录）确认回归通过；
同步 render.mjs 后须重新套用上面的 vendor delta，并用 `courses/rag/` 做一次渲染快照核对
（渲染输出与现有成品近字节一致），再更新本表 sha256 与日期。

## 快照核对记录（2026-08-18，vendor 时一次性核对）

- `courses/rag/` 16 个课时页（pageTemplate 产物）：**16/16 与现有成品逐字节一致**（含 delta 行）
- `reference/*.html`：一致
- `index.html`：**不一致（已知边界）**——成品首页在课程上线后有人工演化
  （meta description、`:root --course-mark` 样式、改版首页布局），render 的首页模板是简版。
  手写课不走本管线、不受影响；生成课首页由 render 产出即最终形态。
  若站长要生成课首页对齐 rag 手工版外观，属 render 首页模板增强，另开票。
