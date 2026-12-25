---
name: project-basic
description: downloader-gateway 项目的基础开发规范，适用于 Python、uv、Vue、插件、fnOS 原生 FPK 打包、NAS 部署、SSH 排障和项目文档维护任务。
---

# downloader-gateway 项目开发规范

本文件是本仓库的开发与环境约定。处理本项目的代码、构建、部署或文档任务时，先阅读本文件，再阅读与任务相关的源码和 `docs/` 文档。

为了节省上下文窗口，读取文档时应先按照标题选择真正需要的文档读取，不得读取与当前任务相关度不高的内容。

## 1. 项目定位与基本原则

- 项目目标平台是 **fnOS（飞牛 NAS）**，以 **Native 原生应用 + FPK** 为主要交付方式。
- Docker 是旧部署方式，后续会淘汰。新功能、构建和验证优先保证原生 FPK 可用；除非用户明确要求，不要新增 Docker 方案、把 Docker 作为验证目标或擅自删除旧 Docker 文件。
- 开发机是 Windows 11，使用 PowerShell；NAS 是 Linux/fnOS，生命周期脚本使用 Bash。不要在 Windows 本地直接执行 NAS 的 Bash 命令，也不要把 PowerShell 语法写进 `cmd/main`。
- 修改应精确、完整且保持现有行为，不做与任务无关的重构、格式化或依赖升级。先检查工作区，保留用户已有修改。
- 不要把未实际执行的命令、测试或远程验证说成已完成；无法执行的检查要明确说明原因。

## 2. 固定环境与访问信息

| 项目 | 约定 |
| --- | --- |
| 开发系统 | Windows 11，PowerShell |
| Python | **Python 3.12**，项目声明为 `requires-python = ">=3.12"` |
| Python 环境 | 使用 **uv** 创建和维护项目根目录的 `.venv`，不要依赖系统 Python 或全局 pip |
| Node.js | 使用 **fnm** 管理开发机 Node 环境；fnOS 应用依赖为 `nodejs_v22`，开发时优先与 Node 22 对齐 |
| 开发机代理 | `http://127.0.0.1:7890` |
| NAS | fnOS，地址 `192.168.2.4` |
| NAS SSH | `ssh zzh@192.168.2.4`，使用 `zzh` 账户；不要在文件中写入密码、私钥或令牌 |
| NAS 安装工具 | NAS 上可使用 `appcenter-cli` 安装 FPK |
| 项目文档 | 统一放在 **`docs/`**（即项目的 doc 文档目录），不要在根目录或源码目录散落新增说明文档 |

代理是开发机的回环地址，只代表开发机自身。不要直接把 `127.0.0.1:7890` 写入 fnOS 服务配置并期待它连接开发机；NAS 运行时需要使用 NAS 自己能访问的网络和代理配置。

## 3. 仓库结构与修改边界

- `main.py`：应用入口，解析参数、加载插件并启动 Uvicorn。
- `api.py`：FastAPI API 和前端静态文件托管；修改接口时同时检查前端调用和响应模型。
- `plugin.py`、`capability.py`：插件生命周期和能力注册框架。
- `task.py`、`worker.py`：任务与下载调度相关逻辑。
- `system_settings.py`、`dirs.py`：设置模型、设置持久化和运行目录约定。
- `plugins/<插件ID>/`：插件源码。插件入口必须导出 `PluginMain`，并遵循现有插件基类和能力接口。
- `ui/`：Vue 3 + Vite 前端；`ui/dist/` 是构建产物，后端会直接托管它。
- `fnos.downloader-gateway/`：原生 FPK 骨架，包括 `manifest`、`cmd/main`、配置、图标和应用资源。这里与 `build_fpk.py` 是原生打包的源文件，不要只修改生成目录。
- `build_fpk.py`：合并源码、插件、UI、yt-dlp，用 `uv export` 从 `uv.lock` 导出 `requirements.txt`，并调用 `fnpack` 构建 FPK。
- `build/`、`.venv/`、`ui/node_modules/`、`data/`、`tmp/` 等是生成物、环境或运行时数据，不要手工编辑或把其中的文件当作源码。
- `Dockerfile`、`docker-entrypoint.sh` 仅作为旧方式参考，除非任务明确涉及，不要改动。

## 4. 本地开发流程

### 4.1 Python 环境

在仓库根目录执行：

```powershell
uv sync
uv run python --version
```

使用 `uv run` 执行项目命令，依赖以 `pyproject.toml` 和现有锁文件为准。不要为了运行项目改用系统 pip，也不要把 Windows 的 `.venv` 拷贝到 NAS。

本地启动后端：

```powershell
uv run python main.py --host 127.0.0.1 --port 7000 -v DEBUG
```

如下载或解析需要走开发机代理，可使用应用自身的 `--proxy` 参数：

```powershell
uv run python main.py --host 127.0.0.1 --proxy http://127.0.0.1:7890
```

### 4.2 Node 与前端

先用 fnm 确认当前 Node 环境，不要假设系统全局 Node 版本：

```powershell
fnm current
node --version
npm --version
```

前端依赖和构建在 `ui/` 目录进行：

```powershell
Set-Location ui
npm ci
npm run build
Set-Location ..
```

需要前端开发服务器时，在 `ui/` 执行 `npm run dev`。Vite 开发端口为 `5173`，`/api` 会代理到 `http://127.0.0.1:7000`，因此后端需另行启动。

### 4.3 开发机代理

只为当前 PowerShell 进程设置代理时：

```powershell
$env:HTTP_PROXY = "http://127.0.0.1:7890"
$env:HTTPS_PROXY = $env:HTTP_PROXY
$env:ALL_PROXY = $env:HTTP_PROXY
```

`build_fpk.py` 的 `--proxy` 参数用于下载 yt-dlp；其优先级高于 `ALL_PROXY`、`HTTPS_PROXY`、`HTTP_PROXY` 环境变量。不要把代理设置误认为已经完成了 NAS 端依赖安装配置。

## 5. Python、插件与接口规范

- 使用 Python 3.12 语法和现有类型标注风格，优先复用项目已有的 Pydantic 模型、设置模型和异步任务机制。
- 插件应继承现有 `Plugin` 基类，提供合法的 `author`、`version`、`description` 等元数据，并实现 `on_load` 与 `on_unload` 生命周期。
- 通过 `regist_capability` 注册能力，不要绕过框架直接修改全局能力表。任务型能力实现异步 `run`，服务型能力实现异步 `start`/`stop`；卸载时释放连接、任务和其他资源。
- 插件设置优先继承 `PluginSettings`，遵循 `extra='forbid'` 和赋值校验约定；运行状态与 Pydantic 元数据字段分离，私有运行状态使用现有的下划线约定。
- 使用 `dirs.py` 和 fnOS 注入的路径/环境变量处理数据、临时文件、日志和媒体目录。不要在源码中硬编码开发机路径，也不要假设服务以 `zzh` 或 root 身份运行。
- 阻塞或耗时操作不要无意识地阻塞 FastAPI 事件循环；沿用现有任务/异步边界，并保持取消、异常和日志行为一致。
- 修改 `/api` 的路径、请求体、响应体或设置结构时，检查 `ui/` 的调用、类型和错误处理，并更新相关文档。
- 注释只解释不直观的逻辑，保持现有代码风格；不要借任务之名进行全仓库格式化或无关清理。

## 6. FPK 原生构建规范

### 6.1 构建前置条件

1. 使用 uv 的 Python 3.12 环境。
2. 前端有最新的 `ui/dist/`；UI 有改动时必须先执行 `npm run build`。
3. Windows 开发机已安装 `fnpack`，且 `fnpack` 在 `PATH` 中。完整构建由 `build_fpk.py` 自动调用它。
4. 首次下载 yt-dlp 或切换版本时需要网络；构建缓存位于 `build/cache/`。

### 6.2 常用命令

在仓库根目录执行：

```powershell
# 只合并并检查打包目录，不调用 fnpack
uv run python build_fpk.py --no-fnpack --proxy http://127.0.0.1:7890

# 完整构建 FPK
uv run python build_fpk.py --proxy http://127.0.0.1:7890
```

根据任务需要使用参数：

- `--skip-ui`：仅在 UI 未变化且 `ui/dist/` 已存在时使用，不能用来掩盖前端未构建的问题。
- `--version <版本>`：只覆盖本次打包目录中的 `manifest` 版本，不会自动修改 `pyproject.toml`。
- `--ytdlp-version <版本>`：指定 yt-dlp release；默认版本和下载地址由 `build_fpk.py` 维护。
- `--no-fnpack`：只生成 `build/fnos.downloader-gateway/` 打包目录，仍可能下载 yt-dlp。

正常完整构建的产物为 `build/downloader-gateway.fpk`。不要直接编辑 `build/` 中的 staging 文件；应修改源码、UI 源文件或 `fnos.downloader-gateway/` 骨架后重新构建。

### 6.3 依赖与运行时约束

- 当前方案**不把 Python wheels 或依赖环境打进 FPK**，只携带由 `uv export` 从 `uv.lock` 导出的 pip 兼容 `requirements.txt`（打包机需要 uv，运行时不需要）。
- venv **仅在安装/升级时创建**：`cmd/install_callback` 和 `cmd/upgrade_callback` source 共享 helper `cmd/common` 的 `setup_venv()`，用 `python -m venv` 强制重建 `${TRIM_APPDEST}/.venv`，再用 pip 根据 `requirements.txt` 安装依赖。`cmd/main` 运行时只检查 venv 是否存在并用绝对路径直接运行，不创建 venv、不执行 activate。因此 NAS 必须能访问依赖源，或另行配置其可用代理。
- 不要恢复“构建时下载全部 wheels 并离线打包”的旧方案，除非用户明确要求改变部署设计。
- `manifest` 当前声明 `python314:nodejs_v22` 依赖，服务端口默认为 `7000`。修改端口、依赖或入口时，要同时检查 manifest、生命周期脚本、前端和文档。
- `cmd/main` 和 `cmd/common` 必须保持 Bash/LF 和 fnOS 生命周期语义。不要脱离应用中心、在未设置 `TRIM_APPDEST`/`TRIM_PKGVAR` 的情况下直接运行启动脚本，以免路径退化为错误位置。

## 7. NAS 安装、验证与排障

### 7.1 安装流程

只有在用户要求部署或实机验证时才进行会改变 NAS 状态的操作；安装、升级、重启、停止、卸载和删除文件前，明确要执行的命令，不要擅自扩大操作范围。

典型部署命令如下（在 Windows PowerShell 执行复制，在 NAS 上执行安装）：

```powershell
scp build/downloader-gateway.fpk zzh@192.168.2.4:/tmp/
ssh zzh@192.168.2.4
```

登录 NAS 后：

```bash
appcenter-cli install /tmp/downloader-gateway.fpk
```

如果当前 fnOS 版本的 CLI 参数不同，先查看 `appcenter-cli --help`，不要猜测升级、卸载或强制覆盖参数。不要把密码写入命令、脚本或文档。

### 7.2 当前实例的常用路径

| 路径 | 用途 |
| --- | --- |
| `/var/apps/downloader-gateway/` | 应用安装根和生命周期资源 |
| `/vol1/@appcenter/downloader-gateway/` | 应用文件，对应 `TRIM_APPDEST` |
| `/vol1/@appdata/downloader-gateway/` | 应用数据，对应 `TRIM_PKGVAR`，包含端口文件、PID 文件、运行日志和 pip 缓存回退目录 |
| `/vol1/@apphome/downloader-gateway/` | 应用 home |
| `/var/log/apps/downloader-gateway.log` | fnOS 应用启动日志 |
| `/vol1/@appdata/downloader-gateway/downloader-gateway.log` | 应用进程日志 |

`/vol1` 是当前 NAS 实例的实际路径；编写可移植逻辑时优先使用 `TRIM_*` 变量，不要把卷名硬编码为通用规则。

只读排障可使用：

```bash
tail -n 100 /var/log/apps/downloader-gateway.log
tail -n 100 /vol1/@appdata/downloader-gateway/downloader-gateway.log
curl -i http://127.0.0.1:7000/
```

### 7.3 fnOS 特有注意事项

- 应用中心通常以专用服务用户运行应用，而不是 SSH 的 `zzh` 用户；服务用户的 `PATH`、`HOME` 和写权限与 SSH 会话不同。
- 保留 `cmd/common` 对可写 `PIP_CACHE_DIR` 的回退逻辑（`${TRIM_PKGTMP}/.cache/pip` → `${PKGVAR}/.pip-cache`）。不要仅因 SSH 中 `which python` 成功，就假设安装/服务进程也能找到相同的解释器。
- 当前主机 Python 3.14 的常见路径是 `/var/apps/python314/target/bin/python`；这是主机现状，不应替代脚本的动态查找。
- 安装后至少检查应用状态、启动日志和 `http://127.0.0.1:7000/`。若依赖安装失败，先区分网络/代理、Python、pip、缓存权限和服务用户问题，再修改代码。

## 8. 验证与交付要求

按改动范围选择最小但足够的验证，不要为了形式执行无关的全量操作：

- Python 改动：运行已有的针对性测试或可重复的最小 smoke 验证；至少对改动的 Python 文件做语法/编译检查。仓库中的手动下载脚本需要真实 URL 和网络，不要冒充自动化测试。
- UI 改动：运行 `ui/` 下的 `npm run build`，并检查后端托管的 `ui/dist/` 是否更新。
- 打包脚本、manifest、生命周期或原生部署改动：先运行 `--no-fnpack` 检查，再在具备 `fnpack` 时完整构建 FPK；需要实机保证时进行 NAS 安装和接口检查。
- Bash 生命周期脚本（`fnos.downloader-gateway/cmd/` 下的 `main`、`common`、各 callback 等）：在 Windows 开发机上只用 `bash -n` 做语法检查，**不要尝试在本地执行或做功能测试**（Git Bash/MSYS 对 `ln -s`、服务用户环境等的模拟与真 Linux 不等价，测试结果不可信）；功能验证一律通过 NAS 实机安装和检查完成。
- 文档改动：确认文档位于 `docs/`，命令、路径和版本与当前源码一致。
- 交付前检查 `git diff` 和 `git status`，确保只包含任务相关文件，没有误加入 `.venv`、缓存、运行时数据或临时文件。
- 最终说明实际修改、已运行的验证及其结果；未运行的测试、未执行的 NAS 部署和仍存在的环境限制必须明确列出。
