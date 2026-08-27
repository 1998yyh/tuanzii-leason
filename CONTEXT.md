# 团子课堂

课程门户站 + 课程生成服务同仓双区：门户索引真实课程、对访客可见；生成服务驱动 AI 自动生产课程，站长从开课表单一路跑到闸门、发布上架。

## Language

**站长（Chief）**:
生成服务唯一预设的操作者，对应 tuanzi-server-base 账号体系中的特定账号。dev-token 签发的 sub 固定为 `chief` 即源于此。
_Avoid_: 用户、创作者、管理员

**登录（Login）**:
在 /login 页提交账号密码，经本服务代理到 tuanzi-server-base 换取 access token 的动作。产出物是 JWT——登录是「凭证获取」，与鉴权不是一回事。
_Avoid_: 鉴权、认证

**鉴权（Auth）**:
受保护请求携带 Bearer access token、服务端本地验签的过程。只回答「令牌是否合法」，不回答「用户是谁」。
_Avoid_: 登录

**页面壳（Page Shell，已退役）**:
2026-08 前旧控制台的形态：公开可开的 HTML 骨架，本身不含数据；数据全部走 JWT 保护的 API。已被 workbench SPA 取代（整个 SPA 公开直出，等价语义）。
_Avoid_: 公开页面

**登录页（Login Page）**:
`/login` 独立路由，全站唯一登录入口；受保护页面 401 时统一跳转至此，登录成功经 next 参数回跳原页。

**dev-token**:
本地开发直签的 access token（sub=chief，24h），`POST /api/auth/dev-token` 仅在 DEV_LOGIN=1 时可用；生产不配该变量即 404。是特性不是漏洞。
_Avoid_: 后门、测试令牌

**控制台（Console）**:
workbench SPA 的集合称谓，站长唯一的操作台面。四一级菜单（课程/任务/新建课程/Agent 设置）+ 三详情页（过程/验收/闸门）+ 独立登录页，2026-08 按 issues/0008 spec 重建完成（Vue 3，取代旧六页面壳）。
_Avoid_: 后台、管理端、前端（歧义——门户区也是前端）

**workbench**:
控制台 SPA 的代码所在（仓库根 `workbench/`）：Vue 3 + Vite + TypeScript + naive-ui（无 Pinia）。dev 走 vite 代理，生产由 FastAPI 直出 `dist/`（提交进 git，CVM 不装 node）。

**任务尝试（Task Attempt）**:
一次从开课表单到课程发布的独立执行记录，拥有独立的过程日志与工作区。草案失败后的重新生成会创建新的任务尝试，并关联来源任务；不会覆盖原失败证据。
_Avoid_: 覆盖重跑、同一任务重置

**续跑（Resume Generation）**:
已锁定任务在正文生成失败后，从已保存的批次进度继续生产的动作；它不是新的任务尝试，也不从头重复已通过的批次。
_Avoid_: 重试（歧义）、重新生成全部课程

**回收站（Task Trash）**:
终态任务的可恢复暂存状态。任务在七天回收期内保留日志与工作区，并可恢复到删除前状态；到期后才清理其受管工作区与记录。
_Avoid_: 立即删除、课程下架

**SPA 伺服回退（SPA Fallback）**:
FastAPI 末尾 mount 的 `SPAStaticFiles` 行为：文件命中直出，未命中回退 index.html 交给前端路由；未知 `/api`·`/preview`·`/health` 路径排除在回退之外保 JSON 404。

**ConsoleShell**:
控制台骨架组件（侧导航 + 顶栏登出 + 内容区 router-view）；登录页不走壳，其余页面全嵌壳内。
