# 登录 token 存 localStorage、不代理 refresh

登录拿到的是 tuanzi-server-base 签发的 access token（默认 2h），浏览器存 localStorage `tuanzii_token`，请求带 `Authorization: Bearer` 头（SSE 因原生 EventSource 不能设头，用 fetch 流解析）。登录代理只回传 accessToken、丢弃 refreshToken，本服务不提供 refresh 端点——token 过期即回 /login 重登。

**Considered Options**: HttpOnly Cookie 被否——服务预设单站长自用，XSS 不在威胁模型首位，而改 cookie 要动验签、代理、SSE 三处并引入 CSRF 语义，复杂度不成比例。代理 refresh 被否——单站长每天重登几次成本可忽略，refresh 的存储/轮换/作废语义属过度设计；嫌 2h 短的正解是调 server-base 的 `JWT_EXPIRES_IN`。
