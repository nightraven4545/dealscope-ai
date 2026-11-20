import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => ({
  server: {
    port: 5173, strictPort: true,
    proxy: { '/api/v1': { target: loadEnv(mode, '.', 'API_').API_PROXY_TARGET || 'http://127.0.0.1:8000' } },
  },
}))
