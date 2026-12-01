import { fileURLToPath, URL } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

// 工程根目录（frontend/ 的上一级），统一配置 .env 放在那里
const rootDir = fileURLToPath(new URL('..', import.meta.url))

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, rootDir, '')
  return {
    plugins: [vue()],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    // 客户端代码（import.meta.env）也读取根目录 .env，暴露 VITE_ 开头的变量
    envDir: rootDir,
    server: {
      // 端口来自根目录 .env 的 FRONTEND_PORT；被占用时自动顺延，或 npm run dev -- --port XXXX
      port: Number(env.FRONTEND_PORT) || 5174,
      strictPort: false,
      // 后端只在仿真机 localhost 运行，前端通过代理转发，手机/WiFi 设备也能正常使用
      proxy: {
        '/paperapi': {
          target: 'http://127.0.0.1:6174',
          changeOrigin: true,
          rewrite: (p) => p.replace(/^\/paperapi/, ''),
        },
        '/lit': {
          target: 'http://127.0.0.1:6173',
          changeOrigin: true,
          rewrite: (p) => p.replace(/^\/lit/, ''),
        },
      },
    },
  }
})
