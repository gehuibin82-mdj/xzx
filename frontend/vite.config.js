import { fileURLToPath, URL } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiTarget = env.VITE_API_BASE_URL || 'http://localhost:8002'
  const useHttps = env.VITE_HTTPS === 'true'

  return {
    server: {
      host: '0.0.0.0',
      port: 5173,
      allowedHosts: 'all',
      https: useHttps,
      headers: {
        'Content-Security-Policy': "default-src 'self' 'unsafe-inline' 'unsafe-eval'; script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; media-src * blob: data:; connect-src * https:; img-src * data: blob: https:;",
      },
      proxy: {
        '/uploads': {
          target: apiTarget,
          changeOrigin: true,
          secure: false,
        },
        '/api/ai': {
          target: apiTarget,
          changeOrigin: true,
          secure: false,
          timeout: 300000,
        },
        '/api/asr': {
          target: apiTarget,
          changeOrigin: true,
          secure: false,
          timeout: 120000,
        },
        '/api/word': {
          target: apiTarget,
          changeOrigin: true,
          secure: false,
        },
        '/api/word-book': {
          target: apiTarget,
          changeOrigin: true,
          secure: false,
        },
        '/api/english': {
          target: apiTarget,
          changeOrigin: true,
          secure: false,
          timeout: 120000,
        },
        '/api': {
          target: apiTarget,
          changeOrigin: true,
          secure: false,
          rewrite: (path) => path.replace(/^\/api/, ''),
          timeout: 120000,
        },
      },
    },
  plugins: [
    vue(),
    process.env.NODE_ENV !== 'production' ? vueDevTools() : null,
  ].filter(Boolean),
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  build: {
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks: {
          'element-plus': ['element-plus', '@element-plus/icons-vue'],
          'echarts': ['echarts'],
          'vue-vendor': ['vue', 'vue-router', 'pinia'],
          'utils': ['axios', 'markdown-it', 'katex', 'xlsx'],
        },
      },
    },
    chunkSizeWarningLimit: 1500,
    },
  }
})
