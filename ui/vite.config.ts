import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 构建产物默认输出到 ui/dist, 与后端托管路径一致, 无需额外配置
export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      // 开发模式下把 API 转发到后端, 端口按你的实际配置修改
      '/api': 'http://127.0.0.1:7000',
    },
  },
})
