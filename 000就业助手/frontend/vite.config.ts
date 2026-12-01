import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 后端地址：默认 6175；启动器 / 启动服务.bat 会通过 VITE_BACKEND_API
// 环境变量指向 端口配置.ini 里配置的 BACKEND_PORT
const backendApi = process.env.VITE_BACKEND_API ?? 'http://127.0.0.1:6175'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5175,
    proxy: {
      '/api': {
        target: backendApi,
        changeOrigin: true,
      },
    },
  },
})
