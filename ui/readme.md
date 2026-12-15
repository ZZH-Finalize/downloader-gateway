# Downloader Gateway UI

基于 Vue 3 + Vite + Element Plus + vue-json-ui-editor 的前端界面。

## 功能

1. **主页**: URL 输入框 + 下载按钮, 提交到 `POST /api/download`; 任务列表每 2 秒轮询 `GET /api/task` 更新状态, 支持取消任务。
2. **设置页**: 左侧菜单第一项固定为 System, 其余项通过 `GET /api/plugins` 获取; 点击后调用 `GET /api/schema` 或 `GET /api/schema/{plugin_id}` 获取 JSON Schema, 使用 `vue-json-ui-editor` 渲染表单; 保存时对比变更项并逐项调用 `PATCH /api/settings/{path}?value=...`。

## 开发

```bash
cd ui
npm install
npm run dev
```

开发服务器默认运行在 `http://localhost:5173`, `/api` 请求会代理到后端 `http://127.0.0.1:7000` (见 `vite.config.js`)。

## 构建

```bash
npm run build
```

构建产物输出到 `dist/` 目录。
