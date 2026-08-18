# 24 — 生产部署与 deploy.sh 退休

Type: ticket
Status: ready-for-agent
Blocked by: 23（发布端到端）

## 要构建什么

服务上 CVM 生产并拆掉旧发布链路：systemd 常驻（venv 装依赖不碰系统 Python、EnvironmentFile 注入双密钥、日志进 journald、开机自启崩溃重拉）、Nginx 反代把公网新端口转给只绑 127.0.0.1 的服务、一次性 bootstrap 脚本承接 deploy.sh 的装机职责（装 Nginx / 注释默认 80 server / 放行 firewalld·SELinux）——之后 deploy.sh 整个退休，rsync --delete 时代结束。

## 验收标准

- [ ] systemd unit：venv 依赖、`ANTHROPIC_API_KEY` + `JWT_SECRET` 走 EnvironmentFile、journald 日志、崩溃重拉
- [ ] Nginx 反代 server 配置落 repo（参照现有 conf 的 `__LISTEN_PORT__` / `__WEB_ROOT__` 占位符模式），服务仍只绑 `127.0.0.1`，API key / 发布权限不出网
- [ ] bootstrap 一次性脚本：装 Nginx、注释默认 80 server（保留 `tuanzii-default-server-disabled` 标记）、放行 firewalld / SELinux；执行完输出提醒人工去腾讯云控制台放行安全组入站端口
- [ ] deploy.sh 退休（装机职责已拆解给 bootstrap，跨机推送职责已被单一发布口取代）
- [ ] README 部署章节同步：新部署 / 发布流程替代 deploy.sh 说明
- [ ] 生产演练：CVM 上 systemd 拉起服务，公网（手机）登录后完整走一次流程
