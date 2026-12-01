import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueJsx from '@vitejs/plugin-vue-jsx'
import vueDevTools from 'vite-plugin-vue-devtools'

// https://vite.dev/config/
// 后端地址：默认 6173；启动器（文献管理启动器.exe）启动时通过
// VITE_BACKEND_API 环境变量自动指向 端口配置.ini 里配置的 BACKEND_PORT，
// 改端口后无需再手动改这里。
const backendApi = process.env.VITE_BACKEND_API ?? 'http://127.0.0.1:6173'

export default defineConfig({
  plugins: [
    vue(),
    vueJsx(),
    vueDevTools(),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    proxy: {
      '/api': {
        target: backendApi,
        changeOrigin: true,
      },
    },
  },
})
