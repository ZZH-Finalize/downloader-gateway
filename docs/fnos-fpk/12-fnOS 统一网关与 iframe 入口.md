# fnOS 统一网关与 iframe 入口

本文说明 downloader-gateway 如何接入 fnOS 统一网关（`trim_open_gateway`），桌面图标如何以 `iframe` 方式打开，以及如何在保留 TCP 直连 HTTP API 的同时兼容网关的前缀转发。

## 背景

fnOS 统一网关是一个 root 进程 `/usr/trim/bin/trim_open_gateway`，监听 TCP `5666`/`5667`；fnOS 的 nginx 把 `^~/ogh` 反向代理到它的 unix socket。第三方应用（参考 fygo-browser）接入统一网关的约定是：

- 应用在 `${TRIM_APPDEST}/app.sock` 提供一个 **HTTP unix socket** 服务；
- 入口 `ui/config` 声明 `type: "iframe"` 及一组网关字段；
- manifest 声明 `micro_app = true`。

实测 fygo 的 `app.sock` 对**带前缀全路径**和**去前缀路径**都返回 200，说明网关转发时前缀处理不确定，因此**应用侧必须同时兼容两种路径**。

## 双监听架构

`main.py` 在单进程内同时运行两个 uvicorn 监听，用 `asyncio.gather` 并发启动：

| 监听 | 地址 | 用途 |
| --- | --- | --- |
| TCP | `system_settings.network.host`:`args.port`（默认 7000） | 保留现有直连 HTTP API，端口逻辑不变 |
| UDS | `${TRIM_APPDEST}/app.sock` | 供 fnOS 统一网关转发 iframe 请求 |

关键约束：

- **UDS 路径固定**为 `dirs.TARGET_PATH / 'app.sock'`（`dirs.TARGET_PATH` 即 `${TRIM_APPDEST}`，未设置时回退 `.`），不新增任何命令行参数。
- **双监听只在 fnOS 上生效**：仅当 `TRIM_APPDEST` 环境变量已设置且当前平台支持 `AF_UNIX`（`hasattr(socket, 'AF_UNIX')`）时才创建 UDS 监听。Windows 开发机（无 `TRIM_APPDEST`）保持单 TCP 监听，现有行为完全不变。
- **socket 文件清理**：启动前删除残留的旧 socket 文件，避免 bind 报 `Address already in use`；进程退出时再次清理。
- **退出信号**：uvicorn 的 `capture_signals` 机制会在任一监听退出后重放信号，使其余监听随之退出，因此无需额外的跨监听退出包装。

## app.sock 约定

- 路径：`${TRIM_APPDEST}/app.sock`。
- 类型：HTTP unix socket（`AF_UNIX`），由 uvicorn 的 `uds=` 参数提供，uvicorn 会把 socket 权限设为 `0o666`。
- 生命周期：随应用进程启动而创建、退出而删除；不持久化。
- 统一网关只要求 `app.sock` 提供 HTTP 服务即可，不需要 fygo 式的 runtime start/stop 命令协议。

## iframe 入口字段

`fnos.downloader-gateway/app/ui/config` 中入口 `downloader-gateway.main` 的网关相关字段：

| 字段 | 值 | 说明 |
| --- | --- | --- |
| `type` | `"iframe"` | 桌面窗口 iframe 加载，而非浏览器新标签页 |
| `microApp` | `true` | 声明为微应用，配合 manifest 的 `micro_app` |
| `gatewaySocket` | `"app.sock"` | 网关转发的目标 socket 文件名（相对 `${TRIM_APPDEST}`） |
| `gatewayPrefix` | `"/app/downloader-gateway"` | 网关分配给本应用的路径前缀 |
| `url` | `"/app/downloader-gateway/"` | 访问路径，**必须带尾斜杠**，UI 相对路径依赖它 |
| `port` | `""` | iframe 入口不声明端口 |
| `protocol` | `"http"` | 自适应协议 |
| `allUsers` | `true` | 所有用户可见 |

manifest 侧新增 `micro_app = true`；`service_port = 7000`、`checkport = true` 保持不变（与 fygo 的 `service_port = 0` 不同，见下方回退方案）。

## 前缀兼容

网关转发时可能保留完整前缀，也可能剥掉前缀，两种都要能路由：

- **后端**：`api.py` 的 `GatewayPrefixMiddleware` 在请求路径以 `/app/downloader-gateway` 开头时剥掉前缀再交给路由。TCP 直连请求不会带该前缀，因此对直连无副作用。
- **前端**：
  - `ui/vite.config.ts` 设置 `base: './'`，构建产物使用相对资源路径，iframe 下 `/app/downloader-gateway/` 能正确加载 `./assets/...`。
  - `ui/src/api.ts` 的 `resolveApiPath()` 把 `/api/...` 解析为相对当前文档路径：iframe 下文档路径为 `/app/downloader-gateway/` → 请求 `/app/downloader-gateway/api/...`（经网关到 UDS，middleware 剥前缀）；直连 `http://host:7000/` 与 vite dev（5173）下文档路径为 `/` → 请求 `/api/...`（不变）。
  - 路由是 hash 路由，无需改动。

## 回退方案

`micro_app = true` 与 `service_port = 7000` 并存未经实机验证（fygo 是 `service_port = 0` + `checkport = false`）。若实机 iframe 入口异常，回退方案是：

- manifest 改为 `service_port = 0` + `checkport = false`；
- TCP 监听仍保留（端口逻辑不变），只是应用中心不再管理该端口。

## 实机验证步骤（NAS）

代码与 FPK 构建产物交付后，由用户在 NAS 上手动验证：

1. 安装 FPK 后确认应用启动，`app.sock` 已生成：`ls -l ${TRIM_APPDEST}/app.sock`。
2. 通过 unix socket 直连验证 HTTP 服务：`curl --unix-socket ${TRIM_APPDEST}/app.sock http://localhost/`。
3. 桌面点击图标，确认 iframe 入口能打开并正常加载 UI 与 API。
4. 直连 `http://127.0.0.1:7000/` 确认 TCP 监听与原有 API 不受影响。