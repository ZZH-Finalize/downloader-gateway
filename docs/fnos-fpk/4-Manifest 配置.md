# Manifest 配置

manifest 文件是应用的"身份证"，定义应用基本信息和运行属性。文件名为 `manifest`（无扩展名），放在应用包根目录。

## 应用标识

| 字段 | 必填 | 说明 |
|------|------|------|
| `appname` | 是 | 应用唯一标识符，系统范围内唯一 |
| `version` | 是 | 版本号，格式 `x[.y[.z]][-build]`，如 `1.0.0`、`2.1.3-beta` |
| `display_name` | 是 | 应用中心和应用设置中显示的名称 |
| `desc` | 是 | 应用详细介绍，支持 HTML 格式 |

## 系统要求

| 字段 | 必填 | 说明 |
|------|------|------|
| `arch` | 否 | **已废弃**，原固定为 `x86_64` |
| `platform` | 否 | V1.1.8+ 新增，默认 `x86`。可选值：`x86`、`arm`、`loongarch`（暂未支持）、`risc-v`（暂未支持）、`all`（即将支持，如 Docker 应用）。**不支持多个值** |
| `source` | 是 | 固定为 `thirdparty` |

## 开发者信息

| 字段 | 必填 | 说明 |
|------|------|------|
| `maintainer` | 否 | 应用开发者或开发团队名称 |
| `maintainer_url` | 否 | 开发者网站或联系方式 |
| `distributor` | 否 | 应用发布者 |
| `distributor_url` | 否 | 发布者网站 |

## 安装和运行控制

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `os_min_version` | — | 支持的最低系统版本，如 `0.9.0` |
| `os_max_version` | — | 支持的最高系统版本，如 `0.9.100` |
| `ctl_stop` | `true` | 是否显示启动/停止功能。`false` 时隐藏按钮和运行状态 |
| `install_type` | 空 | 空 = 用户选择存储位置 `/vol${x}/@appcenter/`；`root` = 安装到系统分区 `/usr/local/apps/@appcenter/` |
| `install_dep_apps` | — | 依赖应用列表，格式 `app1>2.2.2:app2:app3`，系统按列表顺序自动安装 |

## 用户界面

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `desktop_uidir` | `ui` | UI 组件目录路径（相对于应用根目录） |
| `desktop_applaunchname` | — | 应用中心启动入口，对应 `{desktop_uidir}/config` 中的 entry ID |

## 端口管理

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `service_port` | — | 应用监听端口号，系统启动前检查占用（仅支持单个端口） |
| `checkport` | `true` | 是否启用端口检查，`false` 时不检查占用 |

## 权限控制

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `disable_authorization_path` | `false` | `true` 时应用设置页面不显示授权目录操作 |

## 应用更新

| 字段 | 说明 |
|------|------|
| `changelog` | 应用更新日志，升级时展示，应用详情页显示为"新功能"介绍 |

## 完整示例

```ini
appname         = myapp
version         = 1.0.0
display_name    = 我的应用
desc            = 这是一个示例应用，展示了 manifest 文件的基本用法
arch            = x86_64
source          = thirdparty
maintainer      = 张三
maintainer_url  = https://example.com
distributor     = 示例公司
distributor_url = https://company.com
os_min_version  = 0.9.0
desktop_uidir   = ui
desktop_applaunchname = myapp.APPLICATION
service_port    = 8080
checkport       = true
install_dep_apps = mariaDB:redis
```
