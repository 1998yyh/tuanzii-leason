# 23 — 发布端到端：课对访客可见

Type: ticket
Status: ready-for-agent
Blocked by: 14（发布原语）、22（发布闸门）

## 要构建什么

最后一公里：站长在闸门页点「发布」，服务执行 14 的发布原语——本地跑 build.py 净化、dist/ 本地拷进 web 根、生成课 git commit && push 回 origin；课立刻对访客可见，全程无需站长手动跑任何命令。手写课（rag / langchain 现状）也走同一个 CVM 单一发布口：Mac 写 → push → CVM pull → 网页触发发布，两类课共用一个口、web 根只有一个写入者。

## 验收标准

- [ ] 闸门放行 → publish → 访客视角门户立刻看到新课，零手动命令
- [ ] 生成课 git commit && push 回 origin（方案 X），CVM 磁盘挂了有异地副本
- [ ] web 根只有服务一个写入者：无 SSH、无 rsync --delete
- [ ] 手写课验证：rag 从同一发布入口触发发布成功（CVM 本地路径，无需再 push）
- [ ] 访客在门户看不到任何生成中状态或过程痕迹（单轨红线，门户零改动）
