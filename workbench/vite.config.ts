import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

// workbench 正式工程：dev 只绑本机；/api、/preview 代理到生成服务（dev.sh 起在 127.0.0.1:9100）
// SSE 流式透传零特殊配置（http-proxy 透传 + 服务端心跳，调研见 docs/research/spa-serving-deploy-path.md）
export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:9100',
      '/preview': 'http://127.0.0.1:9100',
    },
  },
  test: {
    environment: 'happy-dom',
    include: ['tests/**/*.spec.ts'],
  },
})
