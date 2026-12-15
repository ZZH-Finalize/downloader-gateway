import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 后端 API 服务地址(开发时通过代理转发, 避免跨域)
const BACKEND = 'http://127.0.0.1:7000'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: BACKEND,
        changeOrigin: true,
      },
    },
  },
})
