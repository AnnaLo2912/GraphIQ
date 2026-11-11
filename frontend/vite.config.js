import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath, URL } from 'node:url'

// Frontend dev server configuration.
// - Serves the React app in src/
// - Proxies /api requests to the FastAPI backend so the browser never
//   needs to know the backend origin (avoids CORS issues in dev).
// - "@" resolves to src/ so shadcn/ui-style imports work.
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        // 127.0.0.1 (not "localhost"): another local app may also be bound to
        // port 8000 on all interfaces, and "localhost" can resolve to it.
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
