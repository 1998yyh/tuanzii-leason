# 14 — 发布原语纯函数核

Type: ticket
Status: ready-for-agent
Blocked by: 无 —— 可立即开始

## 要构建什么

CVM 单一发布口的核心原语：输入一个已落盘的 `courses/<slug>/`，在本地跑 build.py 净化构建 → 把 dist/ 本地拷贝进 web 根（同机拷贝，无 SSH / 无 rsync --delete）→ 对生成课执行 git commit && push 回 origin。三步的依赖（build 入口、web 根路径、git remote）全部可注入，因此不碰真实生产就能完整测试——这是整个服务回归风险最高的面，做成纯函数核先锁死。

## 验收标准

- [ ] `publish(slug)` 的 build / 拷贝 / git 三个依赖全部可注入
- [ ] Seam 1 测试环境：临时目录当 web 根 + 本地裸仓（`git init --bare`）当 origin stub + `courses/rag/` 当真实 fixture
- [ ] 断言 build 产物正确落到临时 web 根（净化拷贝规则生效，副产物不混入）
- [ ] 断言生成课提交 SHA 存在于裸仓
- [ ] 断言幂等：同一 slug 连续跑两次 publish 不炸、结果一致
- [ ] 测试跑完工作区 `git status` 干净（build.py 重建 courses.json / dist/ 的副作用不污染）
- [ ] web 根更新走独立目录拷贝（先备好再切换），live 站点对 build 拆建窗口免疫
