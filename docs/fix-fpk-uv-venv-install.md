# fpk 打包修复记录：改用主机 uv 在安装时创建虚拟环境

日期：2026-12-17
影响范围：`fnos.downloader-gateway/cmd/main`、`build_fpk.py`、fpk 打包产物

## 背景与需求

原打包方案在构建 fpk 时会把项目全部依赖下载为 wheels 打进包里，安装时用
pip 从本地 wheels 离线安装。这导致：

- 包体积大（依赖 wheels 全部进包）；
- 依赖更新需要重新打包；
- 离线 wheels 与目标平台 Python 版本强耦合（如 `cp312` 标签的 wheel
  只能用于 Python 3.12）。

新方案改为：

1. **打包时**不再下载/捆绑任何依赖 wheels，只把 `pyproject.toml` 带进 fpk；
2. **安装/启动时**由 `cmd/main` 的 `setup_venv` 调用主机上的 [uv](https://docs.astral.sh/uv/)
   创建虚拟环境，并从 PyPI 在线安装 `pyproject.toml` 中声明的依赖。

fnOS 主机（NAS）上已安装 uv（`/home/zzh/.local/bin/uv`）和
python312 应用（`/var/apps/python312/target/bin/python3.12`）。

## 问题一：安装后报 "uv not found on the host"

### 现象

fpk 安装成功，但启动服务时日志（`/var/log/apps/downloader-gateway.log`）报：

```
uv not found on the host. Please install uv (https://docs.astral.sh/uv/) and try again.
```

而通过 SSH 登录 NAS 执行 `which uv` 明明能找到 `/home/zzh/.local/bin/uv`。

### 原因

1. fnOS 的应用中心以**专用服务用户**（`downloader-gateway`，uid 925）运行
   `cmd/main`，其 PATH 只有 `/usr/local/bin:/usr/local/sbin:/usr/bin:/usr/sbin:/bin:/sbin:.`，
   不包含任何用户的 `~/.local/bin`，所以 `command -v uv` 找不到。
2. 旧版 `find_uv` 只探测一组固定路径（`/root/.local/bin/uv`、`/usr/local/bin/uv` 等），
   没有覆盖"普通用户 home 下的 uv"这一实际情况。

### 修复

重写 `cmd/main` 中的 `find_uv`，按以下顺序查找：

1. `command -v uv`（PATH 直接命中）；
2. 动态解析当前用户 home（优先 `$USERPROFILE`，其次
   `getent passwd "$(id -un)"`，再兜底 `eval echo ~$(id -un)`），
   依次探测 `${home}/.local/bin/uv`、`${home}/.cargo/bin/uv`，
   以及 `/root`、`/usr/local/bin`、`/usr/bin`、`/opt/uv/bin` 等固定路径；
3. 最后兜底扫描 `/home/*/.local/bin/uv` 与 `/home/*/.cargo/bin/uv`
   ——覆盖"服务以 root 或专用用户运行、但 uv 是某个普通用户装的"场景
   （本例即命中此项：`/home/zzh/.local/bin/uv`）。

同时错误信息中输出 `user=$(id -un)`、`HOME`、`PATH`，便于以后直接定位。

## 问题二：uv 找到了，但缓存目录初始化失败

### 现象

`find_uv` 修复后，日志变为：

```
error: Failed to initialize cache at `/home/downloader-gateway/.cache/uv`
  Caused by: failed to create directory `/home/downloader-gateway/.cache/uv`: Permission denied (os error 13)
Failed to create Python virtual environment with uv.
```

### 原因

fnOS 以 `downloader-gateway` 用户运行服务，其 HOME 被设为
`/home/downloader-gateway`，但该目录在 NAS 上**不存在或不可写**
（fnOS 的应用数据实际放在 `/vol1/@apphome|@appdata/...` 下）。
uv 默认在 `$HOME/.cache/uv` 建缓存，于是初始化失败。

### 修复

`setup_venv` 在调用 uv 前显式准备缓存目录：

```bash
local uv_cache="${HOME}/.cache/uv"
if ! mkdir -p "${uv_cache}" 2>/dev/null; then
    uv_cache="${PKGVAR}/.uv-cache"
    mkdir -p "${uv_cache}" || { log_err "..."; return 1; }
fi
export UV_CACHE_DIR="${uv_cache}"
```

即：HOME 缓存可用就用，不可用则回退到 `${PKGVAR}/.uv-cache`
（PKGVAR 即 `/vol1/@appdata/downloader-gateway`，由服务用户拥有，必然可写）。

## 问题三（排查过程中发现）：TRIM_PKGVAR 未设置时写 `/app` 被拒

手动以 root 直接执行 `cmd/main start` 调试时出现：

```
mkdir: cannot create directory '/app': Permission denied
```

原因：`PKGVAR="${TRIM_PKGVAR}"`，脱离 fnOS 应用中心手动执行时该变量为空，
`WORKDIR` 退化为 `/app`（root 属主目录）。`setup_venv` 中已加入对
`PKGVAR` 为空的显式报错；正常通过应用中心启动时 fnOS 会注入
`TRIM_PKGVAR`，不受影响。

## 最终验证结果

在 NAS（192.168.2.4）上重新安装 fpk 后：

- uv 通过兜底扫描找到 `/home/zzh/.local/bin/uv`；
- 缓存回退到 `/vol1/@appdata/downloader-gateway/.uv-cache`；
- venv 成功创建于 `/vol1/@appdata/downloader-gateway/venv`
  （基于主机 `/var/apps/python312/target/bin/python3.12`）；
- `uv pip install -r pyproject.toml` 从 PyPI 装齐全部依赖
  （fastapi、uvicorn、uvloop、pydantic、qbotsdk 等 30+ 包）；
- 服务监听 `0.0.0.0:7000`，`curl http://127.0.0.1:7000/` 返回 HTTP 200。

## 相关运行时目录（fnOS 约定）

| 路径 | 说明 |
|------|------|
| `/var/apps/downloader-gateway/` | 应用安装根（cmd/manifest 等，root 属主） |
| `/vol1/@appcenter/downloader-gateway/` | 应用文件（TRIM_APPDEST，代码 + pyproject.toml） |
| `/vol1/@appdata/downloader-gateway/` | 应用数据（TRIM_PKGVAR：venv、app/、pid、log、.uv-cache） |
| `/vol1/@apphome/downloader-gateway/` | 应用 home（服务用户属主） |
| `/vol1/@appshare/downloads/` | 下载共享目录（media 软链目标） |
| `/var/log/apps/downloader-gateway.log` | fnOS 记录的应用启动日志 |

## 注意事项

- `uv pip install` 需要 NAS 能访问 PyPI；若内网环境无法直连，
  需为服务进程配置代理（如 `HTTP_PROXY`/`HTTPS_PROXY` 环境变量）。
- 主机需预装 uv；若未安装，启动日志会给出明确的安装指引。
- Python 3.12 优先使用 fnOS 的 python312 应用；若不存在，
  uv 会尝试自行下载托管的 CPython 3.12（同样需要网络）。