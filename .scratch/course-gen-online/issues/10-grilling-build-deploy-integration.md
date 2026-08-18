# 生成服务与 build.py / deploy.sh 的集成方式

Type: grilling
Status: resolved

## Question

发布闸门放行后、产物已落盘到 `courses/<slug>/`，接下来 build.py（净化生成 courses.json + dist/）和 deploy.sh（rsync 上架）这两步，跟生成服务是什么集成关系？三种候选形态：

1. **纯手动**：服务只在发布闸门屏给确定性指引（「产物已落 courses/，去命令行跑 `python3 build.py` + `./deploy.sh`，腾讯云安全组 9000 需人工放行」），一步不替站长执行。最保守，build/deploy 完全在站长掌控。
2. **服务触发 build、手动 deploy**：站长点「发布」→ 服务自动 exec `python3 build.py`（无副作用的确定性净化一步），但 `deploy.sh`（动生产服务器 + 需密码）仍留站长手动。
3. **服务触发 build + deploy 一条龙**：点「发布」→ 服务把 build + deploy 跑完。最顺滑，但服务得持有服务器凭证、越过了 CLAUDE.md 对 deploy.sh 的 ⚠️ 人工确认边界。

## 约束与已到位输入

- **02** 定「发布决定权永远在站长手里；全自动 ≠ 自动上架」。
- **07** 发布闸门屏已按「手动跑」形态落地指引（倾向形态 1）。
- **CLAUDE.md**：`./deploy.sh` 是 ⚠️ 需先询问操作（动生产 + 需 deploy.env 密码 + 安全组人工放行）；`build.py` 是无副作用的确定性一步；`courses.json` / `dist/` 禁手改（build.py 生成物）。
- 消解此题后，地图 frontier 大概率清空 → 交棒写实施 spec（Not yet specified 只剩「测试策略」这条实现期细节）。

## Answer

立题的三候选形态在 grilling 中被一个**拓扑事实**戳破、重塑：ticket 假设经典链路「产物落 courses/ → build.py → deploy.sh」，但 **02 把服务钉在 CVM 同机、deploy.sh 却是本地 Mac→远程 CVM 的推送工具（README 白纸黑字「在本地跑，不要在服务器上跑」）、git 源真相在 Mac 上**——三者对不齐。服务在 CVM 上「跑 deploy.sh」= 从 CVM SSH 回它自己，不成立。站长据此选择**换发布方式、不用 deploy.sh**。

### 定稿：CVM 单一发布口 + 生成课自动 push 回 origin（模型 A + 方案 X）

**核心不变量**：web 根 `/var/www/tuanzii` 从此**只有 CVM 一个写入者**，git（GitHub `origin`，已存在）是两机对账的唯一底座。三个候选形态里的形态 2（服务 build、手动 deploy）被查明**冗余**——deploy.sh 内部第 88-92 行本就自跑 build.py，CVM 上单跑 build.py 纯属白烧；形态 3 的「一条龙」在同机语境下塌成「本地拷贝」，不再需要服务器凭证。

**deploy.sh 三件活的下场**（拆解后整个退休，知识不丢）：

| deploy.sh 的活 | 性质 | 新归属 |
|---|---|---|
| 装 Nginx / 放行 firewalld·SELinux / 注释默认 80 server | 一次性基建 | 劈成**一次性 bootstrap**，与「每次发一门课」解耦，发布再不重跑 |
| `python3 build.py` | 确定性净化 | 服务在 **CVM 本地跑**（build.py 一行不改，纯 stdlib 原样运行，对齐 08） |
| `rsync -az --delete dist/ → web 根`（走 SSH） | 跨机推送 | 降级为**同机本地拷贝**（一次本地 rsync，无 SSH/sshpass/网络） |

**发布原语**（发布闸门放行后）：
```
服务在 CVM 上 → python3 build.py（本地）→ dist/ 本地拷进 /var/www/tuanzii（web 根，独立目录，对齐上轮 Q2=b2，live 站点对 build 拆建窗口免疫）
                                          → git commit + push 回 origin（方案 X）
→ 课立刻对访客可见
```

**两条日常路径**：
- 生成课（主线）：网页填主题 → CVM 服务 generate（agent 写 md）→ render.mjs → validate-course.mjs 硬卡 → 落 `courses/<slug>/` → 发布闸门点「发布」→ 上面的发布原语。
- 手写课（rag/langchain 现状）：Mac 写 → `git push` → CVM `git pull` → 触发发布（build + 本地拷 + 无需再 push，因为 Mac 已 push）。

**方案 X（生成课自动 push 回 origin，站长拍板）**：CVM 服务发布时 `git commit + push` 把生成课送回 GitHub `origin`。理由：生成课**必须进 git 才算真上线**——CVM 磁盘挂了课就没了，git 是唯一异地副本；且 Mac 随时 `git pull` 拿到。代价：CVM 持一个**限定到本 repo 的 GitHub token**（细节留给实施 spec）。淘汰方案 Y（CVM 不 push、手动对账）：把课的持久化拖成手动活，单人易忘。

**红线全对齐**：build.py 一行不改（服务是**调**它不是绕过）；`courses.json`/`dist/` 禁手改红线不碰；deploy.sh 的 ⚠️ 人工边界随其退休而消解（同机发布不再有「动远程生产服务器 + sshpass 密码」这一危险动作，风险从根上降级）。

### 副作用：拆掉了 rsync --delete 暗雷

「web 根只有 CVM 一个写入者」这条不变量，顺手消解了本可能存在的暗雷——若同时保留 Mac 的 deploy.sh 直推，`rsync --delete` 会把 CVM 生成、但本地 git 尚无的课从 web 根删掉。单一发布口 + 生成课回灌 git 后，不存在第二个写入者，暗雷不复存在。

### 分叉出的新面

grilling 中「服务如何部署」浮现为独立面（仓库拓扑 / 常驻 / 暴露鉴权），已单开并同轮消解 → [服务自身部署形态](11-grilling-service-deployment.md)。
