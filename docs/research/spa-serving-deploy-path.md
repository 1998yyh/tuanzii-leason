# SPA 伺服与构建部署通路调研（ticket 0005）

**日期**: 2026-08-20 · **调研人**: research agent · **基线**: issues/0002（FastAPI 伺服、Nginx 不动、big-bang 切换）

## 结论速览

1. **伺服挂法**：继承 `StaticFiles` 覆写 `get_response`——404 时回退 `index.html`，但 `/api`/`/preview`/`health` 前缀原样抛 404 保 JSON 语义；在 `create_app` 末尾 `app.mount("/", ...)`（Starlette 按注册顺序首个 FULL match 胜出，四条前缀天然排除）。
2. **本地开发**：推荐 **vite dev server 代理**（HMR）；SSE 无需任何特殊配置（http-proxy-3 流式透传，命中代理的请求不经 Vite 变换；`ws`/`changeOrigin` 都不用开）。`vite build --watch` 留作排「dev 好使 build 坏」类问题的对照模式。`dev.sh` 不动，前端另开终端。
3. **生产构建**：推荐 **(a) dist 提交进 git**——部署链路零改动（CVM `git pull && systemctl restart` 即生效），CVM 不装 node/npm；`service/vendor/` 提交构建产物是同款先例。(b) CVM 现场构建留作退路，(c) 本地上传否决（复活已退休的 rsync 第二写入通道）。
4. **测试影响**：83 个测试中仅 **2 个**断言页面壳（都在 `tests/test_auth_login.py`：`test_login_page_public`、`test_shared_auth_js_served`）；另有 1 个用例（`test_dev_token_404_without_env`）依赖 fallback 的 `/api` 排除逻辑才能存活。

---

## 1. 伺服挂法：StaticFiles 子类 + 顺序兜底挂载

### 1.1 一手依据（安装源码实证，非文档转述）

本仓 `service/.venv` 装着生产同款依赖（requirements.txt 精确锁定 fastapi==0.141.1），以下行为全部读自安装源码：

**Starlette 1.6.0 `staticfiles.py`**（`.venv/lib/python3.14/site-packages/starlette/staticfiles.py`）：

- 构造函数 `StaticFiles(directory=..., html=False, check_dir=True, ...)`；`check_dir=True`（默认）时目录不存在**构造期直接 RuntimeError**（40–56 行）。
- `html=True` 行为（134–152 行）：命中目录 → 伺服其 `index.html`（无尾斜杠先 301 补 `/`）；文件未命中 → 先试 `404.html` → 都没有则 **raise `HTTPException(404)`**——这就是 SPA fallback 的覆写缝。
- `lookup_path`（154–173 行）自带 realpath+commonpath 逃逸防护，`..` 与绝对路径打不出 dist。
- `file_response`（175–187 行）自带 etag / last-modified / 304 条件请求——**缓存正确性开箱即用**，index.html 走 etag 重验证不会吃旧版， hashed assets（Vite 产物）文件名即版本。不额外设 cache-control 也正确（KISS，暂不加 immutable 长缓存）。
- 非 GET/HEAD 一律 405（113–114 行）——SPA 只读，无影响。

**Starlette 1.6.0 `routing.py`**：

- `Router.app`（672–697 行）：`for route in self.routes` **按注册顺序**迭代，首个 `Match.FULL` 胜出即返回——「先注册的路由优先」是代码事实，不是惯例。
- `Mount.matches`（394–424 行）：挂载点编译为 `path + "/{path:path}"`，`Mount("/")` 匹配**一切**路径——所以挂 `/` 的兜底 mount 必须最后注册，且 API 语义的 404 保护要靠 fallback 里的前缀排除（见下）。
- `Router.mount`（728–731 行）：`self.routes.append(...)`——注册顺序 = 代码顺序。

**FastAPI 0.141.1 `routing.py`**（`_IncludedRouter`，1586 行起）：`include_router` 在本版本是**惰性活视图**（版本号缓存 + 请求期展开 `original_router.routes`），不是调用期拷贝。这解释了 main.py 的现状——`app.include_router(protected)`（main.py:238）之后定义的 `@protected.*` 端点依然生效（实测路由表含全部 `/api/*`）。对本案的含义：`protected` 路由器在 `app.routes` 里只占 **238 行处那一个槽位**，SPA mount 只要追加在 `create_app` 末尾，全部 `/api/*` 天然在它之前命中。

**Vue Router 官方文档**（router.vuejs.org/guide/essentials/history-mode.html，2026-08-20 抓取）：`createWebHistory()` 模式下「直接访问深层 URL 会 404……需要服务端加 catch-all fallback：URL 不匹配任何静态资产时回同一个 index.html」——fallback 是 HTML5 history 模式的官方要求。

### 1.2 实现写法（最小 diff 思路）

现状（main.py:117–233）：六个页面壳逐个 `HTMLResponse(read_text(...))` + `/static` mount（auth.js）。big-bang 切换时**全删**，换成：

```python
# main.py 顶部（替换 PAGES_DIR/STATIC_DIR 两常量）
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Scope

# 控制台 SPA 构建产物（vite build 输出；console 应用落 service/console/）
CONSOLE_DIST_DIR = Path(__file__).resolve().parent.parent / "console" / "dist"
# history fallback 不回退的前缀：API/预览/探活保持 JSON 404 语义
SPA_NO_FALLBACK = ("/api", "/preview", "/health")


class SPAStaticFiles(StaticFiles):
    """SPA 伺服：文件命中直出；未命中回退 index.html（history 路由官方要求）。

    /api、/preview、/health 前缀不回退——404 原样上抛，由 FastAPI 默认异常
    处理器出 JSON。否则未知 /api/* 会吃到 index.html（200 HTML），API 语义
    崩塌（tests 里 test_dev_token_404_without_env 靠这层排除存活）。
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as e:
            if e.status_code != 404:
                raise
            full = scope["path"]  # Mount 不改 scope["path"]（routing.py:394-424 实证）
            if any(full == p or full.startswith(p + "/") for p in SPA_NO_FALLBACK):
                raise
            return await super().get_response("index.html", scope)
```

```python
def create_app(store: EventStore | None = None,
               console_dist: Path | None = None) -> FastAPI:
    ...
    dist_dir = console_dist or CONSOLE_DIST_DIR
    # 全部路由注册完之后、return 之前，最后挂 SPA：
    # Starlette 顺序匹配（routing.py:672-697）保证 /api、/preview、/health、
    # /static（过渡期若保留）都在它之前命中。
    # check_dir=False：dist 未构建时 app 照常构造（83 个测试不建 dist），
    # 页面请求走 check_config 响亮 RuntimeError——「先 vite build」信号明确，API 不受影响。
    app.mount("/", SPAStaticFiles(directory=dist_dir, html=True, check_dir=False),
              name="console")
    return app
```

改动清单（对 main.py 的最小 diff）：

| 删 | 加 |
|---|---|
| 6 个页面壳路由（`/login`、`/`、`/process/{id}`、`/course/new`、`/review/{id}`、`/gate/{id}`） | `SPAStaticFiles` 子类（~15 行） |
| `PAGES_DIR` / `STATIC_DIR` 常量、`/static` mount | `CONSOLE_DIST_DIR` 常量 + 末尾一行 `app.mount("/", ...)` |
| `service/app/pages/`（6 个 html）、`service/app/static/auth.js` | `create_app(console_dist=...)` 注入参数（测试用） |

`/preview` 路由原样保留（它在 mount 之前注册，天然优先；fallback 的前缀排除是双保险）。**「只绑 127.0.0.1:9100」不变量不动**（`__main__.py` 不碰），Nginx 9200 配置不动（现状已是全量反代 + SSE 关缓冲，SPA 资产同路透传）。

### 1.3 行为边角（已核对源码）

- `/` → `html=True` 目录命中，直接 200 伺服 `index.html`（无重定向）。
- `/process/course-xxx` 等 SPA 路由 → 文件未命中 → fallback → 200 `index.html`（无尾斜杠重定向，因目标不是目录）。
- 未知 `/api/typo` → 前缀排除 → 原样 404 → FastAPI 默认处理器出 `{"detail": "Not Found"}` JSON。
- `POST /` 等非 GET → StaticFiles 405（现状下 `POST /` 是 405「Method Not Allowed」同款，无回归）。
- dist 目录缺失（本地忘 build）：页面请求 RuntimeError 500，API 正常——可接受的响亮失败。

## 2. 本地开发姿势：vite dev server 代理（推荐）

### 2.1 一手依据

**Vite 官方文档 server-options**（vite.dev/config/server-options.html，v8.2.2 页面，2026-08-20 抓取）：

- `server.proxy`：`Record<string, string | ProxyOptions>`，「Any requests whose request path **starts with that key** will be proxied」——前缀匹配，`^` 开头则按正则。
- 「If a request matches any of the configured proxy rules, the request **won't be transformed by Vite**」——命中的请求由代理中间件直接接管写回，不过 Vite 后续变换管线。
- 「**Extends http-proxy-3**」——底层是 http-proxy-3，响应默认流式转发。

**Vite 官方文档 build-options**（vite.dev/config/build-options.html）：`build.watch`（默认 null，设 `{}` 启用 watcher）——即 CLI 的 `vite build --watch`。

### 2.2 SSE 代理注意点（逐条核过）

SSE 是普通 HTTP 长响应，不是 WebSocket：

- **`ws: true` 不需要**——那是 WebSocket 升级专用（官方示例只给 `/socket.io` 类场景）。
- **`changeOrigin` 不需要**——改写 Host/Origin 是给按 Host 分流的虚拟主机目标用的；uvicorn 不按 Host 分流，回环直连原样透传即可。
- **无缓冲问题**——官方契约「命中代理的请求不经 Vite 变换」+ http-proxy-3 流式转发，逐帧透传；与服务端现有 `: ping` 心跳（main.py:908，空闲时每 0.5s 一帧）叠加，挂起等答题期间代理连接也有流量，不被空闲超时掐。
- 唯一的纪律：别用 `configure` 钩子去消费/包装响应流（本案用不到 `configure`）。

### 2.3 配置示意与两案取舍

```ts
// service/console/vite.config.ts
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1',          // 与后端同一回环纪律
    proxy: {
      '/api': { target: 'http://127.0.0.1:9100' },
      '/preview': { target: 'http://127.0.0.1:9100' },
    },
  },
})
```

日常开发双终端：终端 1 `cd service && ./dev.sh`（后端 9100），终端 2 `cd service/console && npm run dev`（vite 5173，浏览器开 5173）。JWT 走 localStorage + 封装 fetch（基线决策 #7），同源 5173 下 `/api` 被代理到 9100，与生产同源同路径——**无 CORS、无跨域凭据问题**。

| | vite dev server 代理（推荐） | `vite build --watch` + 直开 9100 |
|---|---|---|
| 热更新 | HMR，SFC/样式秒级 | 无 HMR，手动整页刷新 |
| 伺服路径 | 与生产不同（vite 伺服壳） | 与生产**完全一致**（FastAPI+子类） |
| 代理变量 | 多一层 http-proxy-3 | 无 |
| 适用 | 日常开发（Vue SFC + Naive UI 调样式 HMR 价值大） | 排「dev 好使、build 后坏」类问题（base 路径、asset URL、fallback 行为）的对照模式 |

**dev.sh 配合**：不动（它只管后端 venv + env）。前端两步写进 `service/README.md` 即可；不建议往 dev.sh 里塞前台进程编排（KISS，俩终端比 nohup 双进程透明）。

## 3. 生产构建通路：dist 提交进 git（推荐 a 案）

### 3.1 现状约束（本仓实证）

- CVM 部署链：`git pull` + `systemctl restart tuanzii-gen`（bootstrap.sh 末尾宣言：「更新代码走 git pull + systemctl restart」）；repo clone 在 `/opt/tuanzii-leason`，systemd `WorkingDirectory=/opt/tuanzii-leason/service`（tuanzii-gen.service）。
- 控制台 dist 由 FastAPI 从 **repo 工作树**伺服（`service/console/dist/`），**不进 `/var/www/tuanzii` web 根**——「web 根只有生成服务一个写入者」约束天然不冲突。
- `.gitignore` 现有 `dist/` 是全局限配（任意深度名为 dist 的目录全忽略），a 案需加例外 `!service/console/dist/`。
- 先例：`service/vendor/` 就是「上游产物拷贝 + 版本凭据（sha256+日期）提交进 git」的同款模式（CLAUDE.md 架构节、VENDOR.md）。

### 3.2 三案对比

| | (a) dist 提交 git（推荐） | (b) CVM 现场构建 | (c) 本地构建上传 |
|---|---|---|---|
| 部署链改动 | **零**——pull+restart 即生效 | bootstrap 加 node 安装节；每次更新多 `npm ci && npm run build` | 需要新上传通道 |
| CVM 新依赖 | 无 | node ≥22（OpenCloudOS 9 AppStream 自带 node 过老，Vite 7/8 要 20.19+/22.12+，得 NodeSource/nvm）+ npm registry 国内镜像配置 | 无 |
| 新故障面 | 无 | npm ci 网络抖动、rolldown/esbuild 平台二进制下载失败、「Mac 能建 CVM 建不了」版本漂移 | 复活 rsync 式推送 |
| 与仓规冲突 | `.gitignore` 加一行例外；产物 diff 噪音 | 树保持源-only | **违背「CVM 单一发布口」**——deploy.sh 正是因此退休 |
| git 体积 | 随构建次数缓慢涨（hashed 文件名每次全换；Naive UI 全量产物 MB 级） | 不涨 | 不涨 |

**(c) 否决理由**：发布原语 `publish.py` 是「课程 → web 根 → git push」专用通路，控制台 dist 既不进 web 根也不该搭它；本地上传等于把已退休的跨机推送请回来，在 web 根之外再造一个写入者。

**(b) 留作退路**，触发条件：产物 diff 噪音不可忍 / 出现多人并行构建的合并冲突 / 站长想守「git 只装源」洁癖。迁移动作：bootstrap.sh 加 NodeSource 安装节 + `npm ci --registry=https://registry.npmmirror.com` + 构建进 systemd `ExecStartPre`。

**(a) 案纪律**（写进实施 ticket）：本地（Mac，开发机）跑 `npm run build`；dist 随功能 commit 或单独 build commit 提交；build 脚本把源 commit sha 写进 `dist/build-stamp.json`（对账用，仿 VENDOR.md 凭据思路）；`.gitignore` 加 `!service/console/dist/`。

## 4. 测试影响面：83 个测试，仅 2 个动页面壳

基线实测：`pytest tests/ -q` → **83 passed**（2026-08-20 本机；CLAUDE.md 写「71 个」已过时，实施时顺手改）。

逐个 grep 实证（`client.get` 全部命中点核对）：除 `/api/*`、`/health` 外，非 API 的 GET 只有两处，都在 `tests/test_auth_login.py`：

| 用例 | 现状断言 | 切换时改法 |
|---|---|---|
| `test_login_page_public`（test_auth_login.py:29–33） | `GET /login` → 200 + 含「登录」 | 改为 SPA 伺服用例：tmp 目录造 `index.html`（哨兵串）+ `assets/app.js`，`create_app(console_dist=tmp)`；断言 `GET /login`、`GET /`、`GET /process/任意` 均 200 且回 index.html（history fallback）；`GET /assets/app.js` 直出 |
| `test_shared_auth_js_served`（test_auth_login.py:36–40） | `GET /static/auth.js` → 200 + 含 `fetchAuth` | **删除**——auth.js 职责过继 composable（基线 #7），`/static` mount 随旧壳删干净 |

**新增 1 个用例**（护排除逻辑）：`GET /api/不存在` → 404 且 `Content-Type: application/json`（防未来有人把 `SPA_NO_FALLBACK` 改坏）。

**隐性依赖警示**：`test_dev_token_404_without_env`（test_auth_login.py:108–112）断言 `POST /api/auth/dev-token` 404——若 fallback 不排除 `/api` 前缀，该用例的 404 会变 200 HTML 而转红。排除逻辑不是洁癖，是有测试把守的语义。

其余 81 个用例不碰页面壳，零改动。`create_app(store=...)` 旧签名兼容（新参数带默认值）。

## 5. 来源清单

一手来源（全部为官方文档或本仓代码，抓取/阅读日期 2026-08-20）：

1. 本仓安装源码 Starlette 1.6.0：`service/.venv/lib/python3.14/site-packages/starlette/staticfiles.py`（构造函数 40–56、html 行为与 404 缝 109–152、逃逸防护 154–173、etag/304 175–187）；`.../starlette/routing.py`（Mount.matches 394–424、Router.app 顺序匹配 672–697、mount append 728–731）
2. 本仓安装源码 FastAPI 0.141.1：`service/.venv/lib/python3.14/site-packages/fastapi/routing.py`（`_IncludedRouter` 惰性路由视图，1586 行起）
3. Vite 官方文档（vite.dev，v8.2.2 页面）：`server.proxy` 前缀匹配 / 命中不经 Vite 变换 / extends http-proxy-3 —— https://vite.dev/config/server-options.html ；`build.watch` —— https://vite.dev/config/build-options.html ；backend-integration 指南（面向「后端渲染 HTML + Vite 供 assets」的 manifest 注入模式，与本案「FastAPI 伺服 index.html」不同，**不采用**）—— https://vite.dev/guide/backend-integration.html
4. Vue Router 官方文档：HTML5 history 模式需服务端 catch-all fallback 回 index.html —— https://router.vuejs.org/guide/essentials/history-mode.html
5. 本仓代码：`service/app/main.py`（页面壳 117–233、SSE 心跳 881–911）、`service/app/__main__.py`（绑定不变量）、`service/deploy/bootstrap.sh`、`service/deploy/nginx-tuanzii-gen.conf`、`service/deploy/tuanzii-gen.service`、`service/dev.sh`、`.gitignore`、`service/tests/`（test_auth_login.py:29/36/108、conftest.py）
